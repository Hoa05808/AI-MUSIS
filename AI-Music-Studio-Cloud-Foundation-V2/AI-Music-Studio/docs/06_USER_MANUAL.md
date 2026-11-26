# User manual (MVP API workflow)

1. Start backend and open `/docs`.
2. Authorize with `X-API-Key`.
3. Create a project, e.g. `Summer Night EDM`.
4. Upload an audio file you own or are licensed to use (`kind=audio`).
5. Upload a background image you own or are licensed to use (`kind=image`).
6. Analyze audio to obtain estimated BPM and beat data.
7. Submit render job with aspect `16:9` or `9:16`.
8. Poll render job until `completed` or `failed`.
9. Download MP4.
10. Verify rights, audio/video quality, platform rules and metadata before publishing.

License status is `unverified` by default. This MVP does not automatically determine whether a track is commercially licensed.
