# Demo walkthrough

**Offline demonstration · synthetic data · no AWS account required**

After [setup](setup.md), run the following in the virtual environment from the project root.

```sh
python -m pytest -q -s tests/unit/test_bma_client.py::test_mock_sentinel_reply
```

```text
MOCKED user: Reply with the word Sentinel.
MOCKED assistant: Sentinel
```

1. Open the [fixture](../tests/unit/test_bma_client.py). The response text is fixed in the test. The client encodes and signs the prompt, receives a simulated HTTP 202, reads an idle status and extracts the assistant item. The test uses a synthetic session ID.
2. Run `python -m pytest -v tests/security/test_authorization.py`. Show that an unauthorized target and an injected approval flag both fail before the backend runs. Compare the allowed health request, which reaches the mock with one bound instance.
3. If the [worker prerequisites](testing.md) are available, run the separate direct transport probe. The real Linux executable performs a local handshake and launches a child. This exercise is independent of the mocked reply.

The demonstration proves request handling, authorization and local protocol behavior. It generates no model output or EC2 findings. The next milestone is a separately authorized live turn.
