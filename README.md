# api-test-framework

基于 **Python 3.10+ / pytest / requests / allure-pytest / PyYAML** 的接口自动化测试框架，以 [jsonplaceholder.typicode.com](https://jsonplaceholder.typicode.com) 作为示例接口。

## ✨ 特性

- **配置驱动**：`config/config.yaml` 维护 `dev` / `test` 两套环境，命令行 `--env` 切换
- **统一客户端**：`api/client.py` 封装 `requests.Session`，自动重试（幂等方法，不含 POST）、指数退避、请求/响应日志
- **业务分层**：`api/post_api.py` 只关心接口路径与参数，断言交给测试用例
- **数据驱动**：`data/post_cases.yaml` 维护用例，`pytest.mark.parametrize` 自动展开
- **断言工具**：`utils/assert_util.py` 封装状态码、字段存在、字段值、列表长度等，失败信息**必含字段路径 / 期望值 / 实际值**
- **双报告**：Allure 主报告 + pytest-html 备用（无需额外 CLI 也能看结果）
- **按天切分日志**：`logs/run.log`，控制台同步打印，保留 30 天
- **用例互相独立**：所有用例固定 id，不依赖执行顺序

## 🗂 目录结构

```
api-test-framework/
├── pytest.ini                 # pytest 全局配置（allure/html/markers 等）
├── conftest.py                # --env 参数 + 全局 fixture
├── requirements.txt
├── README.md
├── LICENSE
├── .gitignore
├── config/
│   ├── config.yaml            # dev / test 环境配置
│   └── env.py                 # 配置加载工具
├── api/
│   ├── __init__.py
│   ├── client.py              # 统一 HTTP 客户端（Session + 重试 + 日志）
│   └── post_api.py            # Posts 业务接口封装
├── testcases/
│   ├── test_posts.py          # 基于 YAML 参数化的 Posts 接口用例
│   └── test_assert_util.py    # 离线单元测试（不访问网络）
├── data/
│   └── post_cases.yaml        # 用例数据
├── utils/
│   ├── __init__.py
│   ├── assert_util.py         # 断言工具
│   └── logger.py              # 日志工具
├── logs/                      # 运行日志（自动按天切分）
├── report/                    # pytest-html 报告输出
└── allure-results/            # Allure 原始结果目录
```

## 🚀 快速开始

### 1. 安装依赖

```bash
python -m venv .venv
.venv\Scripts\activate         # Windows PowerShell
# source .venv/bin/activate   # macOS / Linux

pip install -r requirements.txt
```

依赖清单**只保留直接依赖**，传递依赖交给 pip 自动解析。

### 2. 运行测试

```bash
# test 环境（默认）
pytest

# 显式指定环境
pytest --env test
pytest --env dev

# 只跑离线单元测试
pytest testcases/test_assert_util.py -v

# 只跑冒烟 / 回归（需 pytest.ini 中的 marker）
pytest -m smoke
```

### 3. 查看报告

#### pytest-html（开箱即用，无需额外 CLI）

运行结束后打开 `report/pytest_html.html` 即可。

#### Allure

> ⚠️ **前置条件**：Allure 需要单独安装命令行工具（Java 运行时 + allure commandline），不在 Python 依赖内。
>
> - Windows：`scoop install allure` 或 `choco install allure-commandline`
> - macOS：`brew install allure`
> - 下载：<https://github.com/allure-framework/allure2/releases>

```bash
# 1. 生成原始结果（pytest.ini 已配置 --alluredir=allure-results）
pytest

# 2. 用 Allure CLI 生成可打开的 HTML 报告（会启动本地 server）
allure serve allure-results

# 或生成静态文件再自己打开
allure generate allure-results -o allure-report --clean
allure open allure-report
```

**没装 Allure CLI 时请用 pytest-html 报告**，两者同时生成，不影响。

### 4. 查看日志

控制台同步打印 INFO 级别；文件记录在 `logs/run.log`，按天切分，保留 30 天。

## 📝 新增 YAML 用例

### 步骤 1：在 `data/post_cases.yaml` 对应 action 下追加条目

```yaml
list_posts:
  - name: "你的用例名"
    params:
      _limit: 10
    expect:
      status_code: 200
      list_length: ["", 10]             # 根数组用 ""（空字符串）或 "."
      field_values_each:                # 数组逐项字段检查
        userId: 1
```

### 步骤 2：如果是新的 action，在 `testcases/test_posts.py` 的 `_dispatch` 中加一个分支

```python
if action == "get_user_comments":
    return post_api.get_user_comments(**case.get("path_args", {}))
```

### expect 段字段说明

| 字段 | 含义 | 示例 |
|------|------|------|
| `status_code` | 期望状态码（必配） | `200` |
| `empty_body` | 断言响应体为 `{}` | `true` |
| `field_exist` | 必须存在的字段列表 | `["id", "title", "user.id"]` |
| `field_values` | 字段精确值匹配 | `{"status": "ok"}` |
| `list_length` | 列表长度，`[路径, 期望长度]` | `["", 10]` 根数组；`["items", 5]` 嵌套 |
| `field_values_each` | 数组响应，逐项检查某字段恒等于固定值 | `{"userId": 1}` |

### 路径语法

使用**点号分隔**，如 `data.user.name`；数组下标用数字 `items.0.id`。

> ⚠️ **限制：字段名本身不能包含点号**。JSON 中如果 key 带 `.`，当前解析器无法区分层级与字段名本身。如确有此需求，可改造 `_get_by_path` 支持转义（例如 `data\.name`）。

## 🔌 Retry 策略

`api/client.py` 使用 `urllib3.util.Retry` + `HTTPAdapter`：

| 项 | 值 |
|----|----|
| 重试次数 | 3（可由 `config.yaml` 的 `max_retries` 覆盖） |
| 退避基数 | 0.5 秒 → 实际间隔 0.5 / 1 / 2 秒 |
| 覆盖状态码 | 500 / 502 / 503 / 504 / 429 |
| **允许重试的方法** | **HEAD / GET / PUT / DELETE / OPTIONS / TRACE**（urllib3 默认）；**POST 不重试**，避免重复创建资源 |

如业务需要 POST 也重试（配合幂等 key），可显式设置 `Retry(allowed_methods=frozenset([...]))`。

## 🛡 工程约束已落实

- ✅ 不硬编码 URL：全部从 `config.yaml` 经 `config/env.py` 读取
- ✅ 无真实密钥：示例项目不含任何密钥字段
- ✅ 用例互相独立：固定 id，不依赖执行顺序
- ✅ 中文注释 / docstring
- ✅ 失败断言必含 **字段路径 / 期望值 / 实际值** 三项

## 📦 依赖说明

```txt
pytest==8.3.3            # 测试框架
pytest-html==4.1.1       # HTML 报告（备用）
allure-pytest==2.13.5    # Allure 集成（主报告）
requests==2.32.3         # HTTP 客户端
urllib3==2.2.3           # 重试/连接池（requests 依赖，直接锁版本）
PyYAML==6.0.2            # YAML 解析
```

传递依赖（attrs / certifi / charset-normalizer / idna / pluggy / packaging / iniconfig 等）**由 pip 自动解析**，不显式锁定——干净 venv 安装零失败。

## 📄 License

MIT License — 见 [LICENSE](./LICENSE)。
