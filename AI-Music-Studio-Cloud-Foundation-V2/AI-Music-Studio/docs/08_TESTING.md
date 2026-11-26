# Testing

Run:
```bash
pytest -q
```

Manual integration test:
1. GET /health
2. Create project
3. Upload WAV/MP3 and PNG/JPG
4. Run audio analysis
5. Render both aspect ratios
6. Confirm MP4 plays and audio duration is correct
7. Test invalid API key and unsupported file extension

The MVP test suite is intentionally small; add integration tests with generated test audio/image before production use.
