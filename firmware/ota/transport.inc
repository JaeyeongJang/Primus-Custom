// This is the only outbound HTTP path. No cookies, token, redirect or CA override.
#include "esp_http_client.h"
// Arduino shadows the ESP-IDF certificate bundle header. Use the SDK bundle.
extern "C" esp_err_t esp_crt_bundle_attach(void *conf);
#include "mbedtls/pk.h"
#include "mbedtls/sha256.h"
#include "pl_channel.h"
#include "pl_trust.h"

// The ESP32-S3 Arduino SDK uses internal-only mbedTLS allocation. The 16 KiB
// records can exceed the largest free block while the display and BLE are live.
// Keep TLS records for the OTA worker and the HTTPS server in PSRAM.
// The SDK frees via heap_caps_free. The scale and control tasks are unaffected.
static TaskHandle_t volatile pl_tls_task;
extern "C" void *__real_esp_mbedtls_mem_calloc(size_t,size_t);
extern "C" void *__wrap_esp_mbedtls_mem_calloc(size_t count,size_t size)
{
    const char *task=pcTaskGetName(NULL);
    if ((pl_tls_task && pl_tls_task==xTaskGetCurrentTaskHandle()) ||
        (task && (!strcmp(task,"httpd") || !strcmp(task,"pl-identity"))))
        return heap_caps_calloc(count,size,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    return __real_esp_mbedtls_mem_calloc(count,size);
}

static bool pl_url(const char *url)
{
    if (!strcmp(url, PL_LIST)) return true;
    unsigned major, minor;
    if (sscanf(url,PL_ROOT "firmware/v%4u.%4u/",&major,&minor)!=2 ||
        major>9999 || minor>9999) return false;
    unsigned v=PL_CODE(major,minor);
    if (!pl_channel_version(v) || v<=PL_VERSION) return false;
    char exact[160];
    int len=snprintf(exact,sizeof exact,PL_ROOT PL_PATH,major,minor,major,minor);
    return len>0 && (size_t)len<sizeof exact && !strcmp(url,exact);
}

static bool pl_signed_header(const uint8_t *p,size_t len)
{
    if (len<=PL_HEADER || len>PL_HEADER+72 || memcmp(p,PL_MAGIC,16)) return false;
    mbedtls_pk_context key;
    mbedtls_pk_init(&key);
    uint8_t hash[32];
    bool ok = !mbedtls_pk_parse_public_key(&key,pl_public,sizeof pl_public) &&
        !mbedtls_sha256_ret(p,PL_HEADER,hash,0) &&
        !mbedtls_pk_verify(&key,MBEDTLS_MD_SHA256,hash,sizeof hash,p+PL_HEADER,len-PL_HEADER);
    mbedtls_pk_free(&key);
    return ok;
}

static void pl_send(const uint8_t *buf,size_t n)
{
    for (size_t off=0; off<n && !http_abort;)
        off+=xStreamBufferSend(http_sb,buf+off,n-off,pdMS_TO_TICKS(50));
}

// Runs on the existing network task. Only an authenticated header reaches the LCD.
static void pl_https(void)
{
    const bool list=!strcmp(hreq.url,PL_LIST);
    esp_http_client_config_t cfg={};
    cfg.url=hreq.url;
    cfg.timeout_ms=12000;
    cfg.disable_auto_redirect=true;
    cfg.crt_bundle_attach=esp_crt_bundle_attach;
    cfg.buffer_size=2048;
    cfg.user_agent="Primus-Local-OTA";
    auto h=esp_http_client_init(&cfg);
    if (!h) { http_code=0; return; }
    uint8_t buf[1536];
    size_t got=0;
    int length=-1;
    bool valid=false;
    if (esp_http_client_set_header(h,"Accept-Encoding","identity")==ESP_OK &&
        esp_http_client_open(h,0)==ESP_OK && (length=esp_http_client_fetch_headers(h))>=0 &&
        esp_http_client_get_status_code(h)==200 && !http_abort &&
        (length>0 || esp_http_client_is_chunked_response(h)) &&
        length<=(list ? (int)PL_HEADER+72 : 0x640000)) {
        if (!list) { http_len=length ? (size_t)length : (size_t)-1; http_code=200; }
        // fetch_headers may already have buffered the entire manifest.
        // Drain it even if the HTTP parser reports completion immediately.
        while (!http_abort && (!length || got<(size_t)length)) {
            int k=esp_http_client_read(h,(char*)buf+(list?got:0),sizeof buf-(list?got:0));
            if (k<=0) break;
            got+=(size_t)k;
            if (list) { if (got>PL_HEADER+72) break; }
            else pl_send(buf,(size_t)k);
        }
        valid=esp_http_client_is_complete_data_received(h) && (!length || got==(size_t)length);
    }
    esp_http_client_cleanup(h);
    if (list && valid && !http_abort && pl_signed_header(buf,got)) {
        pl_send(buf,PL_HEADER);
        http_len=PL_HEADER;
        http_code=200;
    } else if (http_code<0) http_code=0;
}
