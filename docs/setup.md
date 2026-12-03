# Local setup

Start with a trusted checkout and Python 3.11 or later. The [package manifest](../pyproject.toml) declares botocore and the pytest test extra. Installation can contact a Python package index. Running the tests requires no AWS credentials.

## Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

## Linux or macOS shell

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[test]"
python -m pip check
python -m pytest -q
```

Run from the checkout root. Use the virtual environment interpreter throughout the [demo](demo.md). The Windows commands work without changing execution policy.

## Configuration

The [example](../.env.example) documents settings for a trusted host process. `Scope.from_env()` reads process variables or an explicit mapping. It does not load dotenv files.

| Variable | Default and meaning |
| --- | --- |
| `SENTINEL_REGION` | Only `us-east-1` is accepted |
| `SENTINEL_ACCOUNT_ID` | Empty by default, otherwise a twelve-digit account |
| `SENTINEL_INSTANCE_IDS` | Empty by default, otherwise comma-separated EC2 IDs |

Keep these settings empty for the offline demo. Tests inject synthetic scope. Empty account or instance scope denies diagnostic dispatch. Never put AWS credentials into these settings.

The optional [WSL2 integration](testing.md) needs a separately prepared Linux environment. The public IAM template is for design review. Local setup never provisions roles or starts a managed session.
