# Developer API smoke (2026-12-20T23:07:30.526130+00:00)

API: `http://127.0.0.1:8080`

## Summary
```json
{
  "passed": 11,
  "failed": 6,
  "skipped": 4,
  "blocked": 1
}
```

## Cases
- [passed] health http=200 55692.0ms {"backend_status":"healthy","judge0_status":"healthy","languages_count":47}
- [passed] auth_missing_api_key http=401 1051.7ms {"detail":"Missing X-API-Key header"}
- [passed] auth_invalid_api_key http=401 2400.1ms {"detail":"Invalid API key"}
- [failed] developer_languages http=500 1183.3ms Internal Server Error
- [failed] developer_runtimes http=500 1206.1ms Internal Server Error
- [passed] api_key_list_masked http=200 1728.6ms keys=1 leaked=False
- [passed] developer_usage http=200 5105.0ms {"period": "2026-12-20", "used": 0, "limit": 100, "remaining": 100}
- [blocked] execute_python_standard http=None 0.0ms Python language unavailable
- [skipped] execute_javascript http=None 0.0ms JS not in catalog
- [skipped] execute_c http=None 0.0ms C unavailable
- [skipped] execute_cpp http=None 0.0ms C++ unavailable
- [skipped] execute_java http=None 0.0ms Java unavailable
- [failed] async_submit http=None 0.0ms no python
- [failed] async_poll_terminal http=None 0.6ms no submission
- [passed] async_invalid_id http=404 3181.8ms {"detail":"Submission not found"}
- [failed] cross_account_submission_isolation http=None 0.0ms no submission
- [passed] packages_search_api_key http=200 1045.6ms {"items":[{"id":1,"name":"numpy","normalized_name":"numpy","summary":"Fundamental package for array computing in Python","description":"NumPy is the fundamental package for scientific computing with Python.","home_page":"https://numpy.org/","approval_status":"approved","is_active":true,"pypi_project
- [failed] api_key_last_used_updated http=200 343.8ms last_used_at=None
- [passed] api_key_revoke_rejected http=401 4071.4ms {"detail":"API key has been revoked"}
- [passed] api_key_expired_rejected http=401 4022.1ms {"detail":"API key has expired"}
- [passed] api_key_rotate http=200 7776.7ms old=401 new=200
- [passed] usage_burst_stable http=200 631.0ms codes=[200, 200, 200, 200, 200]
