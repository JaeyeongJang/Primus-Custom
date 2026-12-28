// Included in web_esp32.cpp (Arduino ESP32 2.x, IDF 4.4, mbedTLS 2.x).
// The issuer signs one leaf, then its private key is discarded. Only the
// public issuer certificate, leaf and device key survive in Naoken NVS.
#include <atomic>
#include <time.h>
#include <esp_system.h>
#include <esp_random.h>
#include <esp_https_server.h>
#include <mdns.h>
#include <mbedtls/oid.h>
#include <mbedtls/pk.h>
#include <mbedtls/sha256.h>
#include <mbedtls/x509_crt.h>
#include <mbedtls/platform_util.h>

namespace primus {
struct Identity {
    uint32_t version, expires;
    char owner[17];
    uint16_t rootLen, leafLen, keyLen;
    uint8_t root[640], leaf[640], key[192];
};
static Identity *id;
static char node[16], host[24], fingerprint[68];
static bool mdnsUp;
static const char *status = "HTTPS 준비 중";
enum Phase { Empty, Working, Saved, NewKey, Failed, Ready };
static std::atomic<int> phase(Empty);
static uint32_t retryAt;
static const uint32_t clockFloor=1704067200u; // 2024-01-01

// Invoked only with station Wi-Fi active, so ESP32 hardware entropy is enabled.
static int randomBytes(void *, unsigned char *out, size_t n) {
    if (hal_wifi_status(nullptr)!=2) return MBEDTLS_ERR_ECP_RANDOM_FAILED;
    esp_fill_random(out,n);
    return 0;
}

static bool keypair(mbedtls_pk_context *key) {
    return !mbedtls_pk_setup(key,mbedtls_pk_info_from_type(MBEDTLS_PK_ECKEY)) &&
           !mbedtls_ecp_gen_key(MBEDTLS_ECP_DP_SECP256R1,mbedtls_pk_ec(*key),randomBytes,nullptr);
}

static bool stamp(time_t when,char out[16]) {
    struct tm t;
    return gmtime_r(&when,&t) && strftime(out,16,"%Y%m%d%H%M%S",&t)==14;
}

// mbedTLS 2.x writes DER at the end of the buffer.
template<size_t N>
static bool compact(uint8_t (&buf)[N],uint16_t &len,int result) {
    if (result<=0 || size_t(result)>N) return false;
    len=uint16_t(result);
    memmove(buf,buf+N-len,len);
    mbedtls_platform_zeroize(buf+len,N-len);
    return true;
}

static bool certificate(mbedtls_pk_context *issuer, mbedtls_pk_context *subject,
                        bool root, time_t now) {
    mbedtls_x509write_cert crt;
    mbedtls_x509write_crt_init(&crt);
    mbedtls_mpi serial;
    mbedtls_mpi_init(&serial);
    char ca[48], cn[48], from[16], until[16];
    snprintf(ca,sizeof ca,"CN=Primus Local %.8s",id->owner);
    snprintf(cn,sizeof cn,"CN=%s",host);
    mbedtls_x509write_crt_set_version(&crt,MBEDTLS_X509_CRT_VERSION_3);
    mbedtls_x509write_crt_set_md_alg(&crt,MBEDTLS_MD_SHA256);
    mbedtls_x509write_crt_set_issuer_key(&crt,issuer);
    mbedtls_x509write_crt_set_subject_key(&crt,subject);
    bool ok=stamp(now-86400,from) && stamp(time_t(id->expires)+(root?86400:0),until) &&
        !mbedtls_mpi_fill_random(&serial,16,randomBytes,nullptr) &&
        !mbedtls_x509write_crt_set_serial(&crt,&serial) &&
        !mbedtls_x509write_crt_set_validity(&crt,from,until) &&
        !mbedtls_x509write_crt_set_issuer_name(&crt,ca) &&
        !mbedtls_x509write_crt_set_subject_name(&crt,root?ca:cn) &&
        !mbedtls_x509write_crt_set_basic_constraints(&crt,root,root?0:-1) &&
        !mbedtls_x509write_crt_set_key_usage(&crt,root?
            MBEDTLS_X509_KU_KEY_CERT_SIGN|MBEDTLS_X509_KU_CRL_SIGN:MBEDTLS_X509_KU_DIGITAL_SIGNATURE) &&
        !mbedtls_x509write_crt_set_subject_key_identifier(&crt) &&
        !mbedtls_x509write_crt_set_authority_key_identifier(&crt);
    if (ok && !root) {
        // GeneralNames containing one dNSName, and EKU containing serverAuth.
        uint8_t n=uint8_t(strlen(host));
        uint8_t san[4+sizeof host]={0x30,uint8_t(n+2),0x82,n};
        memcpy(san+4,host,n);
        const unsigned char eku[]="\x30\x0a\x06\x08" MBEDTLS_OID_SERVER_AUTH;
        ok=!mbedtls_x509write_crt_set_extension(&crt,MBEDTLS_OID_SUBJECT_ALT_NAME,
               MBEDTLS_OID_SIZE(MBEDTLS_OID_SUBJECT_ALT_NAME),0,san,n+4) &&
           !mbedtls_x509write_crt_set_extension(&crt,MBEDTLS_OID_EXTENDED_KEY_USAGE,
               MBEDTLS_OID_SIZE(MBEDTLS_OID_EXTENDED_KEY_USAGE),0,eku,sizeof eku-1);
    }
    if (ok) {
        auto &buf=root?id->root:id->leaf;
        int result=mbedtls_x509write_crt_der(&crt,buf,sizeof buf,randomBytes,nullptr);
        ok=compact(buf,root?id->rootLen:id->leafLen,result);
    }
    mbedtls_mpi_free(&serial);
    mbedtls_x509write_crt_free(&crt);
    return ok;
}

static bool issue(time_t now) {
    id->version=1;
    id->expires=uint32_t(now)+364u*86400u;
    mbedtls_pk_context issuer, server;
    mbedtls_pk_init(&issuer);
    mbedtls_pk_init(&server);
    bool ok=keypair(&issuer) && keypair(&server) &&
        certificate(&issuer,&issuer,true,now) && certificate(&issuer,&server,false,now) &&
        compact(id->key,id->keyLen,mbedtls_pk_write_key_der(&server,id->key,sizeof id->key));
    mbedtls_pk_free(&issuer);
    mbedtls_pk_free(&server);
    return ok;
}

static bool usable() {
    return id->version==1 && id->rootLen && id->rootLen<=sizeof id->root &&
           id->leafLen && id->leafLen<=sizeof id->leaf && id->keyLen && id->keyLen<=sizeof id->key;
}

static void loadOrCreate(void *) {
    char owner[17];
    memcpy(owner,id->owner,sizeof owner);
    bool saved=hal_nvs_nk_read("pl_tls1",id,sizeof *id) && usable() &&
               !memcmp(owner,id->owner,sizeof owner);
    time_t now=time(nullptr);
    int result=Saved;
    if (!saved || now>=id->expires) {
        mbedtls_platform_zeroize(id,sizeof *id);
        memcpy(id->owner,owner,sizeof owner);
        result=(now>=clockFloor && issue(now))?NewKey:Failed;
    }
    if (result!=Failed) {
        unsigned char digest[32];
        if (mbedtls_sha256_ret(id->root,id->rootLen,digest,0)!=0) result=Failed;
        else {
            char *out=fingerprint;
            for (int i=0;i<32;i++) {
                if (i && i%8==0) *out++='\n';
                snprintf(out,3,"%02X",digest[i]); out+=2;
            }
        }
    }
    phase.store(result);
    vTaskDelete(nullptr);
}

static bool identityReady(const char *owner) {
    int state=phase.load();
    if (state==Working || !owner || strlen(owner)!=16) return false;
    if (id && memcmp(owner,id->owner,17)) phase.store(state=Empty);
    if (state==Ready) {
        if (time(nullptr)<time_t(id->expires)) return true;
        phase.store(state=Empty);
        retryAt=0;
    }
    if (state==Saved || state==NewKey) {
        // Commit only on the LCD task and only if the owner's code is still current.
        if (state==NewKey && !hal_nvs_nk_write("pl_tls1",id,sizeof *id)) {
            status="HTTPS 저장 실패";
            retryAt=millis()+60000;
            phase.store(Empty);
            return false;
        }
        phase.store(Ready);
        return true;
    }
    if (state==Failed) {
        status=time(nullptr)<clockFloor?"Wi-Fi 시간 동기화 대기":"HTTPS 생성 실패";
        retryAt=millis()+10000;
        phase.store(Empty);
        return false;
    }
    if (retryAt && int32_t(millis()-retryAt)<0) return false;
    status="HTTPS 준비 중";
    retryAt=millis()+10000;
    if (!id) id=static_cast<Identity *>(heap_caps_calloc(1,sizeof *id,MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT));
    if (!id) { status="HTTPS 메모리 부족"; return false; }
    memcpy(id->owner,owner,17);
    snprintf(node,sizeof node,"primus-%.8s",owner);
    snprintf(host,sizeof host,"%s.local",node);
    phase.store(Working);
    if (xTaskCreatePinnedToCore(loadOrCreate,"pl-identity",12288,nullptr,1,nullptr,0)!=pdPASS) {
        phase.store(Empty);
        status="HTTPS 메모리 부족";
    }
    return false;
}
} // namespace primus
