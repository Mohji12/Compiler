# Developer API smoke (2026-12-21T05:52:31.033913+00:00)

API: `http://127.0.0.1:8080`

## Summary
```json
{
  "passed": 25,
  "failed": 3,
  "skipped": 0,
  "blocked": 0
}
```

## Cases
- [passed] health http=200 1013.3ms {"backend_status":"healthy","judge0_status":"healthy","languages_count":47}
- [passed] auth_missing_api_key http=401 34.7ms {"detail":"Missing X-API-Key header"}
- [passed] auth_invalid_api_key http=401 36.2ms {"detail":"Invalid API key"}
- [passed] developer_languages http=200 783.6ms count=47
- [passed] developer_runtimes http=200 56.3ms ids=['python-standard', 'python-enhanced'] judge0=None enhanced=None
- [passed] api_key_list_masked http=200 67.4ms keys=1 leaked=False
- [passed] developer_usage http=200 87.5ms {"period": "2026-12-21", "used": 0, "limit": 100, "remaining": 100}
- [passed] execute_python_standard http=200 10579.5ms status=Accepted out='Hello from developer API\n30\n' runtime=python-standard
- [passed] execute_python_enhanced_numpy http=200 9985.2ms status=Accepted out='1.24.4\n6\n' runtime=python-enhanced
- [failed] execute_python_stdin_multi http=200 20233.7ms 
- [passed] execute_python_runtime_error http=200 17041.4ms status_id=11
- [passed] error_invalid_runtime http=400 6679.7ms {"detail":"Unknown runtime_id: not-a-runtime"}
- [failed] error_invalid_language http=500 7278.4ms {"detail":"Failed to execute code"}
- [passed] error_empty_source http=422 57.4ms {"detail":[{"type":"string_too_short","loc":["body","source_code"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
- [passed] execute_javascript http=200 12750.7ms status=Accepted out='js-ok\n4\n' runtime=None
- [passed] execute_c http=200 14992.6ms status=Accepted out='c-ok\n' runtime=None
- [passed] execute_cpp http=200 15424.6ms status=Accepted out='cpp-ok\n' runtime=None
- [failed] execute_java http=200 15510.3ms status=Compilation Error out='' runtime=None
- [passed] async_submit http=202 13365.3ms {'id': '3759b381-003d-4d09-ba16-02a8c5d8b6b0', 'token': '81a06936-a249-44ca-8b49-9c95fa0b8dd7'}
- [passed] async_poll_terminal http=200 11954.1ms {"id": "3759b381-003d-4d09-ba16-02a8c5d8b6b0", "token": "81a06936-a249-44ca-8b49-9c95fa0b8dd7", "status_id": 3, "status": "Accepted", "output": "async-ok\n", "error": null, "compile_output": null, "execution_time": 0.141, "memory_kb": 13208, "runtime_id": null, "language_id": 70, "created_at": "2026
- [passed] async_invalid_id http=404 46.2ms {"detail":"Submission not found"}
- [passed] cross_account_submission_isolation http=404 1839.9ms {"detail":"Submission not found"}
- [passed] packages_search_api_key http=200 1031.6ms {"items":[{"id":1,"name":"numpy","normalized_name":"numpy","summary":"Fundamental package for array computing in Python","description":"NumPy is the fundamental package for scientific computing with Python.","home_page":"https://numpy.org/","approval_status":"approved","is_active":true,"pypi_project
- [passed] api_key_last_used_updated http=200 116.7ms last_used_at=2026-12-21T05:54:56
- [passed] api_key_revoke_rejected http=401 600.4ms {"detail":"API key has been revoked"}
- [passed] api_key_expired_rejected http=401 291.0ms {"detail":"API key has expired"}
- [passed] api_key_rotate http=200 819.9ms old=401 new=200
- [passed] usage_burst_stable http=200 366.9ms codes=[200, 200, 200, 200, 200]
