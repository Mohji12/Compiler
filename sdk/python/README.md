# btcCode Studio Python SDK

```bash
pip install -e sdk/python
```

```python
import os
from btccode_studio import BtcCodeClient

client = BtcCodeClient(
    base_url="http://127.0.0.1:8000",
    api_key=os.environ["BTCCODE_API_KEY"],
)

print(client.execute(language_id=71, source_code="print(1+1)"))
print(client.search_packages("numpy"))
```

Never hardcode API keys. Use environment variables or a secrets manager.
