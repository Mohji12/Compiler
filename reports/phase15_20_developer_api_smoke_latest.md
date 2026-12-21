# Developer API smoke (2026-12-21T15:45:40.386984+00:00)

API: `http://127.0.0.1:8080`

## Summary
```json
{
  "passed": 28,
  "failed": 0,
  "skipped": 0,
  "blocked": 0
}
```

## Cases
- [passed] health http=200 2594.0ms {"backend_status":"healthy","judge0_status":"healthy","languages_count":47}
- [passed] auth_missing_api_key http=401 93.0ms {"detail":"Missing X-API-Key header"}
- [passed] auth_invalid_api_key http=401 1393.9ms {"detail":"Invalid API key"}
- [passed] developer_languages http=200 2801.8ms count=47
- [passed] developer_runtimes http=200 199.1ms ids=['python-standard', 'python-enhanced'] judge0=None enhanced=None
- [passed] api_key_list_masked http=200 163.6ms keys=1 leaked=False
- [passed] developer_usage http=200 75.3ms {"period": "2026-12-21", "used": 0, "limit": 100, "remaining": 100}
- [passed] execute_python_standard http=200 11332.9ms status=Accepted out='Hello from developer API\n30\n' runtime=python-standard
- [passed] execute_python_enhanced_numpy http=200 11618.5ms status=Accepted out='1.24.4\n6\n' runtime=python-enhanced
- [passed] execute_python_stdin_multi http=200 16312.5ms lang=Python (3.8.1)#71 status=Accepted out='line1\nline2\n'
- [passed] execute_python_runtime_error http=200 30470.8ms status_id=11
- [passed] error_invalid_runtime http=400 7040.0ms {"detail":"Unknown runtime_id: not-a-runtime"}
- [passed] error_invalid_language http=400 9051.2ms {"detail":"Invalid language ID"}
- [passed] error_empty_source http=422 110.8ms {"detail":[{"type":"string_too_short","loc":["body","source_code"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
- [passed] execute_javascript http=200 14527.8ms status=Accepted out='js-ok\n4\n' runtime=None
- [passed] execute_c http=200 11381.8ms status=Accepted out='c-ok\n' runtime=None
- [passed] execute_cpp http=200 11727.6ms status=Accepted out='cpp-ok\n' runtime=None
- [passed] execute_java http=200 13241.1ms status=Accepted
- [passed] async_submit http=202 6711.4ms {'id': '5e31ae30-6e13-40ed-abaf-11d860f7952f', 'token': '6229ae22-d0e8-47ac-a445-083424d4e68e'}
- [passed] async_poll_terminal http=200 3167.3ms {"id": "5e31ae30-6e13-40ed-abaf-11d860f7952f", "token": "6229ae22-d0e8-47ac-a445-083424d4e68e", "status_id": 3, "status": "Accepted", "output": "async-ok\n", "error": null, "compile_output": null, "execution_time": 0.071, "memory_kb": 10908, "runtime_id": null, "language_id": 71, "created_at": "2026
- [passed] async_invalid_id http=404 51.2ms {"detail":"Submission not found"}
- [passed] cross_account_submission_isolation http=404 3325.9ms {"detail":"Submission not found"}
- [passed] packages_search_api_key http=200 142.8ms {"items":[{"id":1,"name":"numpy","normalized_name":"numpy","summary":"Fundamental package for array computing in Python","description":"NumPy is the fundamental package for scientific computing with Python.","home_page":"https://numpy.org/","approval_status":"approved","is_active":true,"pypi_project
- [passed] api_key_last_used_updated http=200 30.8ms last_used_at=2026-12-21T15:48:18
- [passed] api_key_revoke_rejected http=401 137.2ms {"detail":"API key has been revoked"}
- [passed] api_key_expired_rejected http=401 93.0ms {"detail":"API key has expired"}
- [passed] api_key_rotate http=200 198.2ms old=401 new=200
- [passed] usage_burst_stable http=200 100.6ms codes=[200, 200, 200, 200, 200]
