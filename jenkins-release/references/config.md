# jenkins-release 配置说明

本插件遵循全项目**统一本地配置约定**(见根 README「配置约定」):

- `config.example.json` — 模板,已提交,**不含真实凭据**。
- `config.local.json` — 真实值(含 token),由 `**/config.local.json` 统一 gitignore,不进仓库。

## 启用步骤

1. 复制模板:`cp config.example.json config.local.json`
2. 编辑 `config.local.json`:填 Jenkins 连接信息,并在 `jobs` 里登记你常用的服务(**一次登记,长期复用**)。

## 字段

**连接信息(不变,填一次):**
- `base_url`:Jenkins 根地址。
- `auth.user`:Jenkins 用户名。
- `auth.token`:Jenkins API token(只写在 `config.local.json`;文件已被 git 排除)。

**服务登记表 `jobs`(每个常用服务一条,key 是你自己起的简称):**
- `<简称>.job`:Jenkins 上的 job 名(网页 URL 里 `/job/` 后面那段)。
- `<简称>.branch_param`:承载分支的构建参数名,通常是 `BRANCH`。
- `<简称>.default_branch`:不指定分支时的默认分支。
- `<简称>.default_params`:该服务**每次都要带**的固定参数覆盖(没有就空 `{}`)。临时覆盖会叠加在它之上。

> 不必把 job 的所有参数都写进配置 —— 真实参数由 `get_job_parameters(job)` 现查;`default_params` 只放"这个服务长期固定要改的那几个"。

## 部署时怎么用(不改配置)

部署时**不动配置**,直接说"部署 `<简称>` 服务的 `<分支>`(可顺带:更新 cm / 改命名空间…)",插件会:

1. 在 `jobs` 里按简称查到 `job`;
2. `get_job_parameters(job)` 现查该 job 的参数定义(含中文说明),把你的大白话翻成真实参数名;
3. 组装 `{branch_param: 分支}` + `default_params` + 本次临时覆盖,并 `validate_params` 校验;
4. 校验通过才 `driver.trigger_build(job, 参数)` 触发。

换服务 = 换简称,不用改文件;新增服务才往 `jobs` 里加一条。

API token 获取:Jenkins → 用户 → Configure → API Token。
