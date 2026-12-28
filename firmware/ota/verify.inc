        // The approved manifest signs the complete BIN, including its application descriptor.
        // Hash the buffered copy before opening a flash slot, even on the recovery-capable board.
        uint8_t h[80], digest[32];
        och_read(0,h,sizeof h);
        nk_sha256_t copied;
        nk_sha256_init(&copied);
        for (size_t i=0; i<U.size; i+=OTA_PIECE) {
            if (!(i%(256u*1024u))) hal_wdt_feed();
            size_t n=U.size-i;
            nk_sha256_update(&copied,och[i/OTA_PIECE],n>OTA_PIECE ? OTA_PIECE : n);
        }
        nk_sha256_final(&copied,digest);
        char why[32];
        if (h[12]!=9 || h[13] || (h[3]>>4)!=4 || h[23]!=1 ||
            !head_seen || h[79] || strcmp((char*)h+48,U.expect_build) ||
            !pl_ota_matches(U.expect_build,U.size,digest) || !mem_image_ok(U.size,why,sizeof why)) {
            fail("Update failed","Check the signed release.","Image or signature mismatch");
            return;
        }
        U.file_signed=true;
        U.problem=NULL;
        start_write();
