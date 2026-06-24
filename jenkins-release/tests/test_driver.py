import io
import json
import urllib.error
import pytest
from unittest import mock

import driver


def _fake_response(status=200, body="", headers=None):
    resp = mock.Mock()
    resp.status = status
    resp.read.return_value = body.encode()
    resp.headers = headers or {}
    return resp


def test_get_crumb_parses_field_and_value():
    body = json.dumps({"crumbRequestField": "Jenkins-Crumb", "crumb": "abc123"})
    with mock.patch("urllib.request.urlopen", return_value=_fake_response(body=body)):
        d = driver.JenkinsDriver("https://ci.example.com/", "user", "token")
        field, value = d.get_crumb()
    assert field == "Jenkins-Crumb"
    assert value == "abc123"


def test_get_crumb_returns_none_when_disabled():
    import urllib.error
    err = urllib.error.HTTPError("u", 404, "no crumb", {}, io.BytesIO(b"not found"))
    with mock.patch("urllib.request.urlopen", side_effect=err):
        d = driver.JenkinsDriver("https://ci.example.com", "user", "token")
        field, value = d.get_crumb()
    assert field is None and value is None


def test_trigger_build_posts_with_crumb_and_returns_location():
    crumb_body = json.dumps({"crumbRequestField": "Jenkins-Crumb", "crumb": "abc123"})
    captured = {}

    def fake_urlopen(req):
        # 第一次是 GET crumb,第二次是 POST buildWithParameters
        if req.full_url.endswith("/crumbIssuer/api/json"):
            return _fake_response(body=crumb_body)
        captured["url"] = req.full_url
        captured["method"] = req.method
        captured["crumb"] = req.get_header("Jenkins-crumb")  # 头名大小写不敏感
        captured["data"] = req.data.decode()
        return _fake_response(status=201, headers={"Location": "https://ci.example.com/queue/item/42/"})

    with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
        d = driver.JenkinsDriver("https://ci.example.com", "user", "token")
        location = d.trigger_build("home-service-deploy", {"BRANCH": "feature/x"})

    assert captured["method"] == "POST"
    assert captured["url"].endswith("/job/home-service-deploy/buildWithParameters")
    assert captured["crumb"] == "abc123"
    assert "BRANCH=feature%2Fx" in captured["data"]
    assert location == "https://ci.example.com/queue/item/42/"


def test_get_build_status_parses_building_and_result():
    body = json.dumps({"building": False, "result": "SUCCESS"})
    with mock.patch("urllib.request.urlopen", return_value=_fake_response(body=body)):
        d = driver.JenkinsDriver("https://ci.example.com", "user", "token")
        status = d.get_build_status("home-service-deploy", 128)
    assert status == {"building": False, "result": "SUCCESS"}


def test_get_crumb_reraises_non_404_error():
    err = urllib.error.HTTPError("u", 500, "boom", {}, io.BytesIO(b"err"))
    with mock.patch("urllib.request.urlopen", side_effect=err):
        d = driver.JenkinsDriver("https://ci.example.com", "user", "token")
        with pytest.raises(driver.JenkinsError):
            d.get_crumb()


def test_open_wraps_urlerror_as_jenkinserror():
    err = urllib.error.URLError("connection refused")
    with mock.patch("urllib.request.urlopen", side_effect=err):
        d = driver.JenkinsDriver("https://ci.example.com", "user", "token")
        with pytest.raises(driver.JenkinsError):
            d.get_build_status("home-service-deploy", 1)


def test_trigger_build_encodes_job_name_segment():
    crumb_body = json.dumps({"crumbRequestField": "Jenkins-Crumb", "crumb": "x"})
    captured = {}

    def fake_urlopen(req):
        if req.full_url.endswith("/crumbIssuer/api/json"):
            return _fake_response(body=crumb_body)
        captured["url"] = req.full_url
        return _fake_response(status=201, headers={"Location": "loc"})

    with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
        d = driver.JenkinsDriver("https://ci.example.com", "user", "token")
        d.trigger_build("team/app", {"BRANCH": "x"})
    assert "/job/team%2Fapp/buildWithParameters" in captured["url"]


# ---- get_job_parameters:对任意 job 拉参数定义(含说明)----

_PARAMS_API = json.dumps({"property": [
    {"_class": "hudson.model.ParametersDefinitionProperty", "parameterDefinitions": [
        {"name": "BRANCH", "type": "GitParameterDefinition", "description": "部署分支",
         "defaultParameterValue": {"value": "test"}},
        {"name": "Namespace", "type": "ChoiceParameterDefinition", "description": "选择命名空间",
         "choices": ["music", "music-dev"], "defaultParameterValue": {"value": "music"}},
        {"name": "Update_cm", "type": "BooleanParameterDefinition", "description": "更新应用配置文件",
         "defaultParameterValue": {"value": False}},
    ]}
]})


def test_get_job_parameters_parses_name_type_default_choices_description():
    with mock.patch("urllib.request.urlopen", return_value=_fake_response(body=_PARAMS_API)):
        d = driver.JenkinsDriver("https://ci.example.com", "u", "t")
        params = d.get_job_parameters("music-service-cms-test")
    assert [p["name"] for p in params] == ["BRANCH", "Namespace", "Update_cm"]
    ns = next(p for p in params if p["name"] == "Namespace")
    assert ns["type"] == "Choice"
    assert ns["choices"] == ["music", "music-dev"]
    assert ns["default"] == "music"
    cm = next(p for p in params if p["name"] == "Update_cm")
    assert cm["type"] == "Boolean"
    assert cm["description"] == "更新应用配置文件"


def test_get_job_parameters_empty_when_job_has_no_params():
    api = json.dumps({"property": [{"_class": "other"}]})
    with mock.patch("urllib.request.urlopen", return_value=_fake_response(body=api)):
        d = driver.JenkinsDriver("https://ci.example.com", "u", "t")
        assert d.get_job_parameters("x") == []


# ---- validate_params:用定义校验用户给的覆盖 ----

_DEFS = [
    {"name": "BRANCH", "type": "Git", "choices": None},
    {"name": "Namespace", "type": "Choice", "choices": ["music", "music-dev"]},
    {"name": "Update_cm", "type": "Boolean", "choices": None},
]


def test_validate_params_passes_for_valid_overrides():
    assert driver.validate_params(_DEFS, {"BRANCH": "test", "Update_cm": True, "Namespace": "music"}) == []


def test_validate_params_rejects_unknown_param_name():
    errs = driver.validate_params(_DEFS, {"Update_cmm": True})
    assert any("Update_cmm" in e for e in errs)


def test_validate_params_rejects_invalid_choice():
    errs = driver.validate_params(_DEFS, {"Namespace": "prod"})
    assert any("Namespace" in e for e in errs)


def test_validate_params_rejects_non_bool_for_boolean():
    errs = driver.validate_params(_DEFS, {"Update_cm": "true"})
    assert any("Update_cm" in e for e in errs)


# ---- list_jobs / find_jobs:job 三级解析的实时搜索 ----

_JOBS_API = json.dumps({"jobs": [
    {"name": "music-cms-test"},
    {"name": "folder", "jobs": [
        {"name": "music-home-test"},
        {"name": "sub", "jobs": [{"name": "music-lyric-test"}]},
    ]},
    {"name": "other-service"},
]})


def test_list_jobs_flattens_nested_folders():
    with mock.patch("urllib.request.urlopen", return_value=_fake_response(body=_JOBS_API)):
        d = driver.JenkinsDriver("https://ci.example.com", "u", "t")
        jobs = d.list_jobs()
    assert sorted(jobs) == ["music-cms-test", "music-home-test", "music-lyric-test", "other-service"]


def test_find_jobs_filters_by_keyword_case_insensitive():
    with mock.patch("urllib.request.urlopen", return_value=_fake_response(body=_JOBS_API)):
        d = driver.JenkinsDriver("https://ci.example.com", "u", "t")
        assert d.find_jobs("LYRIC") == ["music-lyric-test"]
        assert sorted(d.find_jobs("music")) == ["music-cms-test", "music-home-test", "music-lyric-test"]


# ---- describe_params:给"本次要设置的参数"附中文说明,供确认 gate 展示 ----

def test_describe_params_attaches_descriptions():
    defs = [
        {"name": "BRANCH", "description": "部署分支"},
        {"name": "Update_cm", "description": "更新应用配置文件"},
    ]
    rows = driver.describe_params({"BRANCH": "test", "Update_cm": True}, defs)
    assert rows == [
        {"name": "BRANCH", "value": "test", "description": "部署分支"},
        {"name": "Update_cm", "value": True, "description": "更新应用配置文件"},
    ]


def test_describe_params_unknown_param_gets_empty_description():
    assert driver.describe_params({"Foo": 1}, []) == [{"name": "Foo", "value": 1, "description": ""}]
