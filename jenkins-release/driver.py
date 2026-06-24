#!/usr/bin/env python3
"""Jenkins 测试环境部署 driver。REST API + Token,仅依赖标准库 urllib。

driver 接口可替换:若 Jenkins 锁死只能 CLI/SSH 或需实时 console 流,
可另写一个同名方法集的 driver 替换,不影响 plugin 上层与核心。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from base64 import b64encode


class JenkinsError(Exception):
    """Jenkins 调用失败;status 为 HTTP 状态码(网络层错误时为 None)。"""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class JenkinsDriver:
    """封装 Jenkins REST 调用。"""

    def __init__(self, base_url, user, token):
        # 规整 base_url 去掉尾部斜杠;预生成 Basic Auth 头
        self.base_url = base_url.rstrip("/")
        self._auth = "Basic " + b64encode(f"{user}:{token}".encode()).decode()

    def _open(self, url, data=None, headers=None):
        """发起请求;有 data 则 POST,否则 GET。返回 (status, body_text, headers)。
        HTTP 错误与网络层错误统一包成 JenkinsError。"""
        method = "POST" if data is not None else "GET"
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", self._auth)
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        try:
            resp = urllib.request.urlopen(req)
            return resp.status, resp.read().decode(), dict(resp.headers)
        except urllib.error.HTTPError as exc:
            # HTTPError 是 URLError 子类,必须先捕获;带上状态码供上层判断
            raise JenkinsError(f"HTTP {exc.code} for {url}", status=exc.code) from exc
        except urllib.error.URLError as exc:
            # 连接拒绝 / DNS / 超时等网络层错误
            raise JenkinsError(f"网络错误 {url}: {exc.reason}") from exc

    def get_crumb(self):
        """获取 CSRF crumb,返回 (header_field, crumb);仅当 CSRF 未启用(404)时返回 (None, None),其余错误上抛。"""
        url = f"{self.base_url}/crumbIssuer/api/json"
        try:
            _, body, _ = self._open(url)
        except JenkinsError as exc:
            if exc.status == 404:  # CSRF 保护未启用
                return None, None
            raise
        data = json.loads(body)
        return data["crumbRequestField"], data["crumb"]

    def trigger_build(self, job, params):
        """触发 buildWithParameters,返回排队 URL(queue Location 头)。job 视为字面 job 名整体编码。"""
        field, crumb = self.get_crumb()
        headers = {field: crumb} if field else {}
        url = f"{self.base_url}/job/{urllib.parse.quote(job, safe='')}/buildWithParameters"
        data = urllib.parse.urlencode(params).encode()
        status, _, resp_headers = self._open(url, data=data, headers=headers)
        if status not in (200, 201):
            raise JenkinsError(f"触发构建失败,HTTP {status}", status=status)
        return resp_headers.get("Location", "")

    def get_build_status(self, job, build_number):
        """查询某次构建状态,返回 {'building': bool|None, 'result': str|None}。"""
        url = f"{self.base_url}/job/{urllib.parse.quote(job, safe='')}/{build_number}/api/json"
        _, body, _ = self._open(url)
        data = json.loads(body)
        return {"building": data.get("building"), "result": data.get("result")}

    def get_job_parameters(self, job):
        """拉取 job 的 Build with Parameters 参数定义,返回
        [{name, type, default, choices, description}];无参数 job 返回 []。
        type 已去掉 'ParameterDefinition' 后缀(如 Git / Choice / Boolean / String)。"""
        tree = "property[parameterDefinitions[name,type,description,defaultParameterValue[value],choices]]"
        url = f"{self.base_url}/job/{urllib.parse.quote(job, safe='')}/api/json?tree={tree}"
        _, body, _ = self._open(url)
        for prop in json.loads(body).get("property", []):
            defs = prop.get("parameterDefinitions")
            if defs is not None:
                return [
                    {
                        "name": p.get("name"),
                        "type": (p.get("type") or "").replace("ParameterDefinition", ""),
                        "default": (p.get("defaultParameterValue") or {}).get("value"),
                        "choices": p.get("choices"),
                        "description": (p.get("description") or "").strip(),
                    }
                    for p in defs
                ]
        return []

    def list_jobs(self):
        """递归列出所有叶子 job 名(展开 folder),返回 [name, ...]。"""
        tree = "jobs[name,jobs[name,jobs[name,jobs[name]]]]"
        _, body, _ = self._open(f"{self.base_url}/api/json?tree={tree}")
        leaves = []

        def walk(node):
            subs = node.get("jobs")
            if subs:  # folder,继续下钻
                for s in subs:
                    walk(s)
            elif node.get("name"):  # 叶子 job
                leaves.append(node["name"])

        for j in json.loads(body).get("jobs", []):
            walk(j)
        return leaves

    def find_jobs(self, keyword):
        """按关键字(大小写不敏感)在全部 job 名里模糊匹配,返回命中的 job 名列表。"""
        kw = keyword.lower()
        return [j for j in self.list_jobs() if kw in j.lower()]


def validate_params(definitions, params):
    """用 get_job_parameters 的定义校验用户给的覆盖 params,返回错误消息列表(空=通过)。

    检查:① 参数名必须在定义内 ② Choice 值必须在 choices 内 ③ Boolean 值必须是 bool。
    未指定的参数交给 Jenkins 用默认值,不在此校验。"""
    by_name = {d["name"]: d for d in definitions}
    errors = []
    for name, value in params.items():
        d = by_name.get(name)
        if d is None:
            errors.append(f"未知参数 '{name}'(该 job 不接受;可选:{sorted(by_name)})")
            continue
        typ = d.get("type") or ""
        choices = d.get("choices")
        if "Choice" in typ and choices and value not in choices:
            errors.append(f"参数 '{name}' 的值 {value!r} 不在可选项 {choices} 内")
        if "Boolean" in typ and not isinstance(value, bool):
            errors.append(f"参数 '{name}' 应为布尔值,实际 {type(value).__name__}")
    return errors


def describe_params(params, definitions):
    """给"本次要设置的参数"附上中文说明,供参数确认 gate 展示。

    只处理 params 里的参数(即用户提到的 + branch + 服务 default_params),
    不枚举 job 的全部参数。description 取自 get_job_parameters 的定义,找不到为空串。
    返回 [{name, value, description}],顺序与 params 一致。"""
    desc = {d["name"]: (d.get("description") or "") for d in definitions}
    return [{"name": k, "value": v, "description": desc.get(k, "")} for k, v in params.items()]
