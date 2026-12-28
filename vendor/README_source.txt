Naoken LCD firmware source, build 20261227_194_9 (2026-12-27)
naoken_fw/ = the firmware (PlatformIO, espressif32@6.5.0 = Arduino 2.0.14), fw_common/ = shared HAL, UART link, fonts.
Build: cd naoken_fw && python -m platformio run
The key files (nk_keys.c, nk_logkey.c, nk_mirrorkey.c) are stubs with zero keys: the official keys are not published.
The server address is written as 'google.com' (a stand-in): replace it with your own server.
src/web/nk_web_assets.c is made from web/ by tools/embed_web.py (PlatformIO runs it at every build; run it by hand for other builds).
docs/ = 사양서 (00 읽어보기부터).
Personal use. No code, images or fonts of the original or other commercial firmwares are included.
