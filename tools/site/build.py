#!/usr/bin/env python3
"""Build the bilingual Apidoc static site.

Sources:
  content/{zh,en}/{php,go,rust,ui}.md
  assets/ (all images are local)

Outputs:
  index.html, en/index.html
  docs/index.html, docs/{php,go,rust,ui}.html
  en/docs/index.html, en/docs/{php,go,rust,ui}.html
  docs.html (redirect kept for old links)
"""
from __future__ import annotations

import datetime
import hashlib
import html
import json
import posixpath
import re
from html.parser import HTMLParser
from pathlib import Path
from string import Template
from xml.sax.saxutils import escape as xml_escape

import markdown
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent / "site"
LANGS = ("zh", "en")
SLUGS = ("php", "go", "rust", "ui")


def _search_version() -> str:
    digest = hashlib.sha256()
    files = [HERE / "build.py", *sorted((HERE / "content").rglob("*.md"))]
    for path in files:
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


SEARCH_VERSION = _search_version()


def _asset_version() -> str:
    digest = hashlib.sha256()
    for rel_path in ("assets/css/style.css", "assets/js/main.js"):
        digest.update((ROOT / rel_path).read_bytes())
    return digest.hexdigest()[:12]


ASSET_VERSION = _asset_version()
HTML_LANG = {"zh": "zh-CN", "en": "en"}
OTHER = {"zh": "en", "en": "zh"}
COPY = {"zh": "复制", "en": "Copy"}
COPIED = {"zh": "已复制", "en": "Copied"}
MENU_OPEN = {"zh": "打开菜单", "en": "Open menu"}
MENU_CLOSE = {"zh": "关闭菜单", "en": "Close menu"}
BACK_TOP = {"zh": "回到顶部", "en": "Back to top"}
PAGE_PREFIX = {"zh": "", "en": "en/"}
DOCS_PREFIX = {"zh": "docs/", "en": "en/docs/"}
IMAGE_LANG = {"zh": "zh", "en": "en"}

# Change SITE_URL if the production host changes. Canonical links, hreflang,
# Open Graph URLs and sitemap.xml are all derived from this value.
SITE_URL = "https://apidoc.erik.xyz"
HOME_REL = {"zh": "index.html", "en": "en/index.html"}
DOCS_HUB_REL = {"zh": "docs/index.html", "en": "en/docs/index.html"}
DONATE_IMAGES = {
    "wechat": "assets/img/weixinpay.png",
    "alipay": "assets/img/alipay.png",
}
SITE_IMAGE_ALT = {
    "zh": "Apidoc：PHP、Go、Rust 通用 API 文档体系",
    "en": "Apidoc: API documentation for PHP, Go and Rust",
}
HOME_IMAGE = {
    "zh": "assets/img/social-preview.svg",
    "en": "assets/img/php/social-preview-en.svg",
}

DOCS = {
    "php": {
        "label": "PHP",
        "version": "v1.3.4",
        "repo": "https://github.com/erikwang2013/apidoc-php",
        "release_url": "https://github.com/erikwang2013/apidoc-php/releases",
        "source_url": "https://github.com/erikwang2013/apidoc-php/blob/main/docs/ATTRIBUTES.md",
        "source_label": {"zh": "完整注解参考：docs/ATTRIBUTES.md", "en": "Full reference: docs/ATTRIBUTES.md"},
        "install": "composer require erikwang2013/apidoc-php",
        "install_lang": "bash",
        "pet": "smile.svg",
        "accent": "php",
        "image": {"zh": "assets/img/social-preview.svg", "en": "assets/img/php/social-preview-en.svg"},
        "image_alt": {"zh": "Apidoc 项目 Social Preview，宠物与注解代码", "en": "Apidoc social preview with the pet and annotation code"},
        "title": {"zh": "PHP 使用指南", "en": "PHP Guide"},
        "h1": {"zh": "PHP API 文档使用指南", "en": "PHP API Documentation Guide"},
        "tagline": {"zh": "PHP 8 attributes 驱动的 API 文档", "en": "Attribute-driven API docs for PHP 8"},
        "summary": {
            "zh": "在 Laravel、ThinkPHP、Hyperf、Webman、Yii2、Yii3 中写 PHP 8 attributes，自动生成可浏览、可调试、可导出的接口文档；27 个协议驱动、9 种定义解析与 UIC-1 统一 UI。",
            "en": "Write PHP 8 attributes in Laravel, ThinkPHP, Hyperf, Webman, Yii2 or Yii3 and get a browsable, debuggable, exportable API portal, with 27 protocol drivers, 9 definition formats and the shared UIC-1 UI.",
        },
        "seo_title": {
            "zh": "PHP API 文档生成指南 · Laravel / ThinkPHP / Hyperf · Apidoc",
            "en": "PHP API Documentation Guide · Laravel, ThinkPHP, Hyperf · Apidoc",
        },
        "meta_description": {
            "zh": "在 Laravel、ThinkPHP、Hyperf、Webman、Yii2、Yii3 中用 PHP 8 attributes 声明接口文档，自动生成可浏览、可调试、可导出的 API 文档；支持 UIC-1 共享 UI、27 个协议调试驱动与 9 种定义解析。",
            "en": "PHP 8 attribute API docs for Laravel, ThinkPHP, Hyperf, Webman, Yii2 and Yii3, with UIC-1 shared UI, 27 protocol debug drivers and 9 definition formats.",
        },
        "seo_keywords": {
            "zh": "PHP API 文档, PHP 8 attributes, Laravel, ThinkPHP, Hyperf, Webman, Yii2, Yii3, MQTT, gRPC, WebSocket, 协议调试",
            "en": "PHP API documentation, PHP 8 attributes, Laravel, ThinkPHP, Hyperf, Webman, Yii2, Yii3, MQTT, gRPC, WebSocket, protocol debugging",
        },
        "sections": {
            "zh": ["安装与框架接入", "注解、参数与响应规则", "任意协议调试与定义解析", "鉴权、导出、场景与排错"],
            "en": ["Install and framework setup", "Annotations, params and responses", "Protocol debugging and definitions", "Auth, exports, scenarios and troubleshooting"],
        },
        "facts": {
            "zh": ["PHP 8 attributes", "6 个框架适配", "27 个调试驱动 + 9 种定义", "读接口 P95 < 10ms"],
            "en": ["PHP 8 attributes", "6 framework adapters", "27 debug drivers + 9 definitions", "Read APIs P95 < 10 ms"],
        },
        "frameworks": "Laravel · ThinkPHP · Hyperf · Webman · Yii2 · Yii3",
    },
    "go": {
        "label": "Go",
        "version": "v1.1.3",
        "repo": "https://github.com/erikwang2013/apidoc-go",
        "release_url": "https://github.com/erikwang2013/apidoc-go/releases",
        "source_url": "https://github.com/erikwang2013/apidoc-go/blob/main/README.md",
        "source_label": {"zh": "完整参考：Go README", "en": "Full reference: Go README"},
        "install": "go get github.com/erikwang2013/apidoc-go",
        "install_lang": "bash",
        "pet": "tongue.svg",
        "accent": "go",
        "image": {"zh": "assets/img/go/zh/architecture.svg", "en": "assets/img/go/en/architecture.svg"},
        "image_alt": {"zh": "apidoc-go 架构图", "en": "apidoc-go architecture"},
        "title": {"zh": "Go 使用指南", "en": "Go Guide"},
        "h1": {"zh": "Go API 文档使用指南", "en": "Go API Documentation Guide"},
        "tagline": {"zh": "类型化结构体随路由注册", "en": "Typed docs registered with routes"},
        "summary": {
            "zh": "接口文档以类型化结构体随路由注册，通过 UIC-1 输出文档 API，内置 Vue UI 与服务端调试执行器；支持 @protocol 协议注解、9 种定义解析、响应缓存、Mock、鉴权与参数自动补全，兼容 8 个 Go 框架。",
            "en": "Declare docs as typed structs next to route registration and serve them over UIC-1 with a built-in Vue UI and server-side debug executors. Supports @protocol annotations, 9 definition formats, response caching, Mock, auth and param inference across 8 Go frameworks.",
        },
        "seo_title": {
            "zh": "Go API 文档生成指南 · Gin / Echo / Fiber / net/http · Apidoc",
            "en": "Go API Documentation Guide · Gin, Echo, Fiber · Apidoc",
        },
        "meta_description": {
            "zh": "用类型化结构体随路由注册声明 Go API 文档，通过 UIC-1 提供内置 Vue UI、服务端调试执行器与 9 种定义解析；兼容 net/http、Gin、Echo、Chi、Fiber、beego、Kratos、go-zero。",
            "en": "Go API docs from typed structs at route registration, with UIC-1, built-in Vue UI, server executors, 9 definition formats and 8 framework adapters.",
        },
        "seo_keywords": {
            "zh": "Go API 文档, net/http, Gin, Echo, Chi, Fiber, beego, Kratos, go-zero, 协议注解, 响应缓存",
            "en": "Go API documentation, net/http, Gin, Echo, Chi, Fiber, beego, Kratos, go-zero, protocol annotations, response cache",
        },
        "sections": {
            "zh": ["安装、Config 与 Router", "Route / Doc / 协议注解", "8 个框架适配器", "鉴权、响应缓存、导出与排错"],
            "en": ["Install, Config and Router", "Route / Doc / protocol annotations", "8 framework adapters", "Auth, response cache, exports and troubleshooting"],
        },
        "facts": {
            "zh": ["类型化 Doc 结构体", "8 个框架适配", "UIC-1 + 服务端执行器", "9 种定义 · ETag/304"],
            "en": ["Typed Doc structs", "8 framework adapters", "UIC-1 + server executors", "9 definitions · ETag/304"],
        },
        "frameworks": "net/http · Gin · Echo · Chi · Fiber · beego · Kratos · go-zero",
    },
    "rust": {
        "label": "Rust",
        "version": "v2.2.2",
        "repo": "https://github.com/erikwang2013/apidoc-rust",
        "release_url": "https://github.com/erikwang2013/apidoc-rust/releases",
        "source_url": "https://github.com/erikwang2013/apidoc-rust/blob/HEAD/README.md",
        "source_label": {"zh": "完整参考：Rust README", "en": "Full reference: Rust README"},
        "install": 'apidoc-rust = "2.2"',
        "install_lang": "toml",
        "pet": "knocking.svg",
        "accent": "rust",
        "image": {"zh": "assets/img/rust/social-preview.svg", "en": "assets/img/rust/social-preview.svg"},
        "image_alt": {"zh": "apidoc-rust 多协议调试概览", "en": "apidoc-rust multi-protocol debugging overview"},
        "title": {"zh": "Rust 使用指南", "en": "Rust Guide"},
        "h1": {"zh": "Rust API 文档使用指南", "en": "Rust API Documentation Guide"},
        "tagline": {"zh": "过程宏在编译期生成文档", "en": "Proc-macro docs generated at compile time"},
        "summary": {
            "zh": "过程宏在编译期生成文档，linkme 静态注册、运行期零成本聚合；支持 45 种协议注解、浏览器直连/服务端受控执行与 9 种定义解析，可通过 `ui: UiMode::Vue` + `ui_path` 复用共享 Vue UI，兼容 axum 与 actix-web。",
            "en": "Proc macros materialize docs at compile time, linkme registers them statically and collection is zero-cost at runtime. Supports 45 protocol annotations, browser and controlled server execution, 9 definition formats, and the shared Vue UI via `ui: UiMode::Vue` + `ui_path`, for axum and actix-web.",
        },
        "seo_title": {
            "zh": "Rust API 文档生成指南 · axum / actix-web · Apidoc",
            "en": "Rust API Documentation Guide · axum, actix-web · Apidoc",
        },
        "meta_description": {
            "zh": "Rust 过程宏在编译期生成 API 文档，支持 45 种协议注解、浏览器直连与服务端受控执行、9 种定义解析与原生/Vue 双 UI；兼容 axum/actix-web，内置鉴权、Mock、AsyncAPI/Swagger/TS 导出与代码生成。",
            "en": "Rust proc-macro API docs with 45 protocol annotations, browser/server debugging, 9 definition formats, native/Vue UI and AsyncAPI/Swagger/TS exports.",
        },
        "seo_keywords": {
            "zh": "Rust API 文档, axum, actix-web, 过程宏, proc macro, MQTT, gRPC, WebSocket",
            "en": "Rust API documentation, axum, actix-web, proc macros, MQTT, gRPC, WebSocket",
        },
        "sections": {
            "zh": ["依赖、宏与编译期规则", "axum / actix-web 接入", "多协议注解与调试", "鉴权、导出、代码生成与排错"],
            "en": ["Dependencies, macros and compile-time rules", "axum / actix-web setup", "Protocol annotations and debugging", "Auth, exports, codegen and troubleshooting"],
        },
        "facts": {
            "zh": ["20+ 属性宏", "45 种协议注解", "9 种定义 · 原生/Vue UI", "本地 p99 < 10ms"],
            "en": ["20+ attribute macros", "45 protocol annotations", "9 definitions · native/Vue UI", "Local p99 < 10 ms"],
        },
        "frameworks": "axum · actix-web",
    },
    "ui": {
        "label": "UI",
        "version": "v3.4.4",
        "repo": "https://github.com/erikwang2013/apidoc-ui",
        "release_url": "https://github.com/erikwang2013/apidoc-ui",
        "source_url": "https://github.com/erikwang2013/apidoc-ui/blob/main/README.md",
        "source_label": {"zh": "完整参考：apidoc-ui README", "en": "Full reference: apidoc-ui README"},
        "install": "npm ci && npm run build",
        "install_lang": "bash",
        "pet": "cute.svg",
        "accent": "ui",
        "image": {"zh": "assets/img/ui/social-preview.svg", "en": "assets/img/ui/social-preview.svg"},
        "image_alt": {"zh": "apidoc-ui 文档界面", "en": "apidoc-ui documentation front-end"},
        "title": {"zh": "apidoc-ui 使用指南", "en": "apidoc-ui Guide"},
        "h1": {"zh": "apidoc-ui API 文档前端使用指南", "en": "apidoc-ui API Documentation Front-end Guide"},
        "tagline": {"zh": "三套后端共用的静态文档前端", "en": "One static front-end for all three backends"},
        "summary": {
            "zh": "Vue 3 + TypeScript 的文档前端，通过 UIC-1 能力协商自动识别 PHP/Go/Rust 后端；支持应用/版本、在线调试、协议面板、分享、缓存、生成器与多格式导出。构建产物为纯静态文件。",
            "en": "A Vue 3 + TypeScript front-end that discovers PHP, Go and Rust backends through UIC-1 capability negotiation, with apps/versions, live debugging, protocol panels, sharing, cache, generators and multi-format exports. The build output is fully static.",
        },
        "seo_title": {
            "zh": "apidoc-ui 使用指南 · Vue 3 API 文档前端 · Apidoc",
            "en": "apidoc-ui Guide · Vue 3 API Documentation Front-end · Apidoc",
        },
        "meta_description": {
            "zh": "Vue 3 + TypeScript 的 API 文档前端，通过 UIC-1 自动识别 PHP/Go/Rust 后端；支持多应用/版本、在线调试、协议面板、分享、缓存、生成器与导出，构建产物为纯静态文件。",
            "en": "Vue 3 + TypeScript API docs front-end with UIC-1 backend discovery, apps/versions, live debug, protocol panels, sharing, cache, generators and exports.",
        },
        "seo_keywords": {
            "zh": "apidoc-ui, Vue 3, TypeScript, API 文档前端, UIC-1, 多后端, Swagger 导出, 协议调试",
            "en": "apidoc-ui, Vue 3, TypeScript, API documentation UI, UIC-1, multi-backend, Swagger export, protocol debugging",
        },
        "sections": {
            "zh": ["构建与部署", "config.js 运行时配置", "UIC-1 多后端自动识别", "调试、分享、缓存与排错"],
            "en": ["Build and deploy", "config.js runtime config", "UIC-1 multi-backend discovery", "Debug, sharing, cache and troubleshooting"],
        },
        "facts": {
            "zh": ["Vue 3.5 + TypeScript", "UIC-1 Contract 1.0", "共享 UI 打包 / 自动识别", "协议、分享、缓存与导出"],
            "en": ["Vue 3.5 + TypeScript", "UIC-1 Contract 1.0", "Packaged UI / auto-discovery", "Protocols, sharing, cache, exports"],
        },
        "frameworks": "Vue 3.5 · Vite 6 · Pinia · Monaco",
    },
}

FAQ = {
    "zh": [
        (
            "Apidoc 是什么？",
            "Apidoc 是一套 PHP、Go、Rust 通用的 API 文档体系：在代码旁声明文档，自动生成可浏览、可调试、可导出的接口文档，并共用同一个静态文档 UI。",
        ),
        (
            "支持哪些框架？",
            "PHP 支持 Laravel、ThinkPHP、Hyperf、Webman、Yii2、Yii3；Go 支持 net/http、Gin、Echo、Chi、Fiber、beego、Kratos、go-zero；Rust 支持 axum 与 actix-web。",
        ),
        (
            "支持非 HTTP 协议吗？",
            "三种语言都支持协议注解与定义解析：PHP 用 Protocol / Channel / Debug，内置 27 个调试驱动，支持浏览器直连与受控中继，并解析 9 种定义格式；Go 用 @protocol，内置 Vue UI 与按构建标签编译的服务端执行器，同样解析 9 种定义；Rust 提供 45 种协议注解、浏览器直连与服务端执行，以及 9 种定义和原生/Vue 双 UI。",
        ),
        (
            "三端能力已经完全一致了吗？",
            "已对齐。UIC-1 的读接口、鉴权、文档、浏览器/中继调试、分享、缓存、生成器与导出由三端完整实现；Go 提供构建标签隔离的服务端执行器与 9 种定义解析，Rust 提供 9 种定义解析与 `ui: UiMode::Vue` 共享 UI。当前版本：UI 3.4.4 / PHP 1.3.4 / Go 1.1.3 / Rust 2.2.2。",
        ),
        (
            "需要数据库或额外后端吗？",
            "Apidoc 本身不要求额外数据库；文档由各语言实现随应用生成，apidoc-ui 构建产物是纯静态文件，可直接部署。",
        ),
        (
            "如何开始？",
            "选择 PHP、Go、Rust 或 apidoc-ui 指南，从安装与最小示例开始；每篇指南都包含框架接入、注解规则、典型场景与排错。",
        ),
    ],
    "en": [
        (
            "What is Apidoc?",
            "Apidoc is a shared API documentation system for PHP, Go and Rust. Declare docs next to your code and get browsable, debuggable and exportable API docs with one static documentation UI.",
        ),
        (
            "Which frameworks are supported?",
            "PHP: Laravel, ThinkPHP, Hyperf, Webman, Yii2 and Yii3. Go: net/http, Gin, Echo, Chi, Fiber, beego, Kratos and go-zero. Rust: axum and actix-web.",
        ),
        (
            "Are non-HTTP protocols supported?",
            "All three editions support protocol annotations and definitions. PHP uses Protocol / Channel / Debug with 27 debug drivers, browser-direct and controlled relay debugging, and 9 definition formats. Go uses @protocol with a built-in Vue UI and build-tag-gated server executors, plus the same 9 formats. Rust offers 45 protocol annotations, browser and server execution, 9 definition formats and native/Vue UI.",
        ),
        (
            "Are all three backends fully aligned?",
            "Yes. UIC-1 read endpoints, auth, docs, browser/relay debugging, sharing, cache, generators and exports are implemented on all three backends. Go adds build-tag-gated server executors and 9 definition formats; Rust adds 9 definition formats and the shared UI via `ui: UiMode::Vue`. Current versions: UI 3.4.4 / PHP 1.3.4 / Go 1.1.3 / Rust 2.2.2.",
        ),
        (
            "Does it need a database or extra backend?",
            "Apidoc does not require an extra database. Docs are generated alongside your application, and the apidoc-ui build output is fully static and can be deployed as-is.",
        ),
        (
            "How do I get started?",
            "Pick the PHP, Go, Rust or apidoc-ui guide and start from the install and minimal example. Each guide covers framework setup, annotation rules, common scenarios and troubleshooting.",
        ),
    ],
}

ADAPTER_GROUPS = [
    {"label": "PHP", "count": 6, "items": ["Laravel", "ThinkPHP", "Hyperf", "Webman", "Yii2", "Yii3"]},
    {"label": "Go", "count": 8, "items": ["net/http", "Gin", "Echo", "Chi", "Fiber", "beego", "Kratos", "go-zero"]},
    {"label": "Rust", "count": 2, "items": ["axum", "actix-web"]},
]

PETS = [
    ("smile.svg", "笑", "Smile", ":emoji-smile:"),
    ("joy.svg", "欢乐", "Joy", ":emoji-joy:"),
    ("cry.svg", "哭", "Cry", ":emoji-cry:"),
    ("depressed.svg", "沮丧", "Depressed", ":emoji-depressed:"),
    ("terrified.svg", "惊恐", "Terrified", ":emoji-terrified:"),
    ("angry.svg", "愤怒", "Angry", ":emoji-angry:"),
    ("coquettish.svg", "撒娇", "Coquettish", ":emoji-coquettish:"),
    ("cute.svg", "卖萌", "Cute", ":emoji-cute:"),
    ("pleasing.svg", "讨好", "Pleasing", ":emoji-pleasing:"),
    ("knocking.svg", "敲打", "Knocking", ":emoji-knocking:"),
    ("facepalm.svg", "捂脸", "Facepalm", ":emoji-facepalm:"),
    ("tongue.svg", "吐舌头", "Tongue", ":emoji-tongue:"),
]

VERSIONS = [
    {
        "key": "php",
        "version": "v1.3.4",
        "title": {"zh": "PHP 8.5/8.6 兼容与 ThinkPHP 8 适配验证（2026-12-29）", "en": "PHP 8.5/8.6 compatibility and ThinkPHP 8 verification (2026-12-29)"},
        "points": {
            "zh": ["PHP 8.5 / 8.6 兼容性验证：全部 PHP 测试套件共 921 项断言在 PHP 8.5.6 通过，PHP 8.6.1 容器同样 0 失败；CI 矩阵覆盖 PHP 8.3 / 8.5 / 8.6", "ThinkPHP 8 适配验证：`extra.think.services` 自动发现 `ThinkPHPService`，`php think service:discover` 正常退出，`/apidoc` 路由与控制器可启动", "修复测试中 `ReflectionMethod::setAccessible()` 的 PHP 8.5 弃用告警；同步更新文档与静态站点的 PHP 版本要求、ThinkPHP 接入说明与测试规模"],
            "en": ["PHP 8.5 / 8.6 compatibility verified: all 921 PHP test assertions pass on PHP 8.5.6 and the PHP 8.6.1 container also reports 0 failures; the CI matrix covers PHP 8.3 / 8.5 / 8.6", "ThinkPHP 8 adaptation verified: `extra.think.services` discovers `ThinkPHPService`, `php think service:discover` exits 0, and `/apidoc` routes and controller boot", "Removed the PHP 8.5 `ReflectionMethod::setAccessible()` deprecation from tests; docs and static site updated for PHP requirements, ThinkPHP setup and test scale"],
        },
    },
    {
        "key": "go",
        "version": "v1.1.3",
        "title": {"zh": "UIC-1 服务端执行器与定义解析", "en": "UIC-1 server executors and definitions"},
        "points": {
            "zh": ["UIC-1 服务端调试执行器按构建标签编译，只声明已编译的协议", "9 种定义解析（proto、WSDL/XSD、GraphQL、OpenAPI、AsyncAPI、JSON Schema、JSON-RPC、XML-RPC、OData EDMX）", "UIPath 直接托管共享 Vue 构建；保留响应缓存、Mock 与 ETag/304"],
            "en": ["UIC-1 server debug executors gated by build tags, advertising only compiled protocols", "9 definition formats (proto, WSDL/XSD, GraphQL, OpenAPI, AsyncAPI, JSON Schema, JSON-RPC, XML-RPC, OData EDMX)", "UIPath serves the shared Vue build; response cache, Mock and ETag/304 remain"],
        },
    },
    {
        "key": "rust",
        "version": "v2.2.2",
        "title": {"zh": "9 种定义解析与共享 Vue UI", "en": "9 definitions and shared Vue UI"},
        "points": {
            "zh": ["45 种协议注解，浏览器直连 + 服务端受控执行，能力列表按编译 feature 生成", "9 种本地定义格式解析（proto、WSDL/XSD、GraphQL、OpenAPI、AsyncAPI、JSON Schema、JSON-RPC、XML-RPC、OData EDMX）", "ui: UiMode::Vue + ui_path 复用三端共享 UI；AsyncAPI 导出与 webhook 捕获保留"],
            "en": ["45 protocol annotations with browser and controlled server execution; capabilities follow compiled features", "9 local definition formats (proto, WSDL/XSD, GraphQL, OpenAPI, AsyncAPI, JSON Schema, JSON-RPC, XML-RPC, OData EDMX)", "Shared UI via ui: UiMode::Vue + ui_path; AsyncAPI export and webhook capture remain"],
        },
    },
    {
        "key": "ui",
        "version": "v3.4.4",
        "title": {"zh": "分享/调试与错误页安全修复", "en": "Share, debug and error page security fixes"},
        "points": {
            "zh": ["`getObjectValueByKey` 拒绝原型链键，下载/分享新窗口校验 URL 协议并加 `noopener`", "调试事件失败原因非字符串不再崩溃，错误页 iframe URL 与查询串拼接修复", "修复调试嵌套 Query/Body/空 Body formdata、Blob 下载回收与非法正则，测试增至 76"],
            "en": ["`getObjectValueByKey` rejects prototype-chain keys; download/share new windows validate URL protocol and add `noopener`", "Non-string debug event failure reasons no longer crash rendering; error iframe URL and query-string POST stitching fixed", "Fixes debug nested Query/Body/empty formdata, Blob download revocation and invalid regex; tests grow to 76"],
        },
    },
]

UI = {
    "zh": {
        "copy": COPY["zh"], "copied": COPIED["zh"], "menu_open": MENU_OPEN["zh"], "menu_close": MENU_CLOSE["zh"], "back_top": BACK_TOP["zh"],
        "nav_languages": "语言实现", "nav_features": "核心能力", "nav_docs": "使用文档", "nav_install": "安装", "nav_versions": "版本", "nav_download": "下载",
        "search": "搜索", "search_title": "搜索站点", "search_placeholder": "搜索文档、注解、协议…", "search_hint": "输入关键词，搜索全部页面", "search_empty": "没有找到匹配内容", "search_loading": "正在加载搜索索引…", "search_results": "条结果", "search_close": "关闭搜索", "search_shortcut": "按 / 打开搜索", "search_error": "搜索索引加载失败",
        "github": "GitHub", "home": "首页", "docs": "使用文档", "read_guide": "阅读使用指南", "open_docs": "打开文档中心",
        "hero_kicker": "Apidoc / PHP · Go · Rust",
        "hero_title": '一套 API 文档体系，<br><span class="mark">三种开发语言</span>。',
        "hero_sub": "在处理器旁声明文档，自动得到可浏览、可调试、可导出的 API 门户。PHP、Go、Rust 共用同一套文档模型与静态 UI。",
        "choose_language": "选择语言", "read_guides": "阅读使用文档",
        "stats_languages": "后端语言", "stats_adapters": "框架适配器", "stats_ui": "共享文档 UI", "stats_pets": "宠物表情",
        "intro_title": "一个项目家族，一套文档体验。",
        "intro_p1": "Apidoc 把接口文档从手写 Markdown 变成代码旁的声明。PHP 版使用 PHP 8 attributes，Go 版使用类型化结构体，Rust 版使用过程宏；三者共享同一套文档模型、在线调试与静态前端，也都支持协议注解。三端都能执行服务端调试并解析定义或 IDL，其中 Go 与 Rust 还可直接托管同一份 Vue UI 构建。",
        "intro_p2": "PHP 版源自 <a href='https://github.com/HGthecode/apidoc-php' target='_blank' rel='noopener'>HGthecode/apidoc-php</a>（<a href='https://packagist.org/packages/hg/apidoc' target='_blank' rel='noopener'>hg/apidoc</a>）；Go、Rust 与 apidoc-ui 由 erikwang2013 维护。每种语言保留自己的安装与接入方式，文档体验保持一致。",
        "intro_source": "从声明到交付，三种语言走同一条文档流水线。",
        "intro_caption": "项目家族 Social Preview。宠物与注解代码。",
        "languages_title": "先选语言，再看文档。",
        "languages_sub": "同一套文档工作流，不同的注解机制、框架适配与构建时机。每种语言都有独立的使用指南。",
        "ui_title": "apidoc-ui · 共享文档前端",
        "ui_sub": "同一份静态文档 UI 通过 UIC-1 能力协商自动识别 PHP、Go、Rust，按后端能力显示调试、分享、缓存与生成器入口。",
        "ui_note": "后端地址与 BACKEND 类型由 config.js 配置；能力协商自动隐藏未实现的功能，并说明原因。",
        "compare_title": "同一个接口，三种写法。",
        "compare_sub": "不需要迁移技术栈。用你现有的语言声明路由与文档，Apidoc 负责生成、调试与交付。",
        "features_title": "同一套文档体验，各自原生。",
        "features_sub": "从在线调试到鉴权、导出与共享 UI，核心工作流一致；具体能力以各语言指南为准。",
        "docs_title": "使用文档是本站的主体。",
        "docs_sub": "每种语言都包含安装、规则、完整示例、典型场景与排错。先选你的技术栈，再按章节深入。",
        "adapters_title": "16 个框架适配器，覆盖主流服务端。",
        "adapters_sub": "PHP 6 个、Go 8 个、Rust 2 个；同一套文档模型，不同的薄适配层。",
        "install_title": "选一种语言，直接开始。",
        "install_sub": "下面是各语言的最小安装命令；框架接入、配置与完整示例在对应指南中。",
        "install_note": "每种指南都从最小可运行示例开始，再展开注解规则、场景与排错。",
        "versions_title": "当前版本",
        "versions_sub": "版本日志与完整变更以各仓库 Releases 为准；四端均已完整实现 UIC-1，协作版本为 UI 3.4.4 / PHP 1.3.4 / Go 1.1.3 / Rust 2.2.2。",
        "release_notes": "查看 Releases",
        "pets_title": "项目宠物，十二种情绪。",
        "pets_sub": "它是一页会走路的文档。每个表情都是独立 SVG，自带动效，并遵循 prefers-reduced-motion。",
        "pets_license": "项目宠物与表情属于项目视觉资产，版权归作者所有，商业使用需取得授权。详见 ASSETS-LICENSE.md。",
        "download_title": '把 Apidoc 带到<br class="br-mobile">你的技术栈。',
        "download_sub": "从 Packagist、Go modules、crates.io 或 GitHub 获取；三套后端共用同一个文档 UI。",
        "download_docs": "打开使用文档", "download_github": "GitHub",
        "footer_tagline": "PHP、Go、Rust 通用 API 文档体系。",
        "footer_guides": "使用指南", "footer_projects": "项目", "footer_about": "关于",
        "footer_assets": "视觉资产版权归作者所有，商业使用需取得授权。",
        "footer_license": "MIT License", "footer_made": "由 erik 维护", "reference_label": "参考项目",
        "docs_hub_title": "API 文档使用指南", "docs_hub_sub": "四种实现，一套文档工作流。选择语言，从安装、规则到场景与排错。",
        "docs_hub_seo_title": "Apidoc 使用文档 · PHP / Go / Rust API 文档指南",
        "docs_hub_meta_description": "四种实现，一套文档工作流。选择 PHP、Go、Rust 或 apidoc-ui，从安装、注解规则、任意协议调试到典型场景与排错，快速搭建 API 文档。",
        "faq_title": "常见问题", "faq_sub": "关于 Apidoc 的常见疑问。",
        "docs_hub_meta": "PHP · Go · Rust · UI",
        "workflow_title": "从声明到交付，五步。", "workflow_sub": "无论使用哪种语言，文档都沿着同一条路径进入生产。",
        "workflow_steps": ["声明", "浏览", "调试", "导出", "部署"],
        "compare_table_title": "核心概念对照", "compare_table_sub": "同一件事在不同语言里的实现方式。",
        "compare_headers": ["概念", "PHP", "Go", "Rust"],
        "compare_rows": [
            ["声明方式", "PHP 8 attributes", "类型化 Doc 结构体", "过程宏属性"],
            ["文档生成时机", "运行时解析控制器", "路由注册时写入", "编译期静态注册"],
            ["UIC-1 统一契约", "完整", "完整", "完整"],
            ["框架适配", "6 个", "8 个", "axum / actix-web"],
            ["在线调试 / Mock", "支持 / 规则表达式", "内置 UI / 按类型生成", "支持 / 15 条 fake 规则"],
            ["协议调试", "27 个驱动，浏览器 + 中继", "@protocol + 服务端执行器", "45 种，浏览器 + 执行器"],
            ["协议定义解析", "9 种格式", "9 种格式", "9 种格式"],
            ["鉴权", "全局与应用密码", "Cookie session + 应用 token", "HMAC-SHA256 token"],
            ["导出", "JSON / TS / Swagger / 分享", "JSON / TS", "Markdown / TS / Swagger / AsyncAPI / 分享"],
        ],
        "docs_next": "继续阅读", "docs_source": "查看源文档", "docs_version": "版本", "docs_install": "安装",
        "docs_back": "返回文档中心", "docs_help": "需要帮助？", "docs_help_text": "到 GitHub Issues 提问，或先看仓库 README。", "docs_issue": "提交 Issue",
        "docs_toc": "本页目录",
        "docs_next_title": "其他语言指南",
        "footer_language": "语言",
        "donate_kicker": "赞赏支持",
        "donate_title": "喜欢这个项目？请我喝杯咖啡",
        "donate_sub": "你的支持会用于文档维护与后续开发。",
        "donate_wechat": "微信赞赏",
        "donate_alipay": "支付宝赞赏",
        "donate_wechat_alt": "微信赞赏二维码",
        "donate_alipay_alt": "支付宝赞赏二维码",
        "donate_wechat_hint": "请使用微信扫一扫",
        "donate_alipay_hint": "请使用支付宝扫一扫",
        "donate_dialog_kicker": "扫码赞赏",
        "donate_close": "关闭",
    },
    "en": {
        "copy": COPY["en"], "copied": COPIED["en"], "menu_open": MENU_OPEN["en"], "menu_close": MENU_CLOSE["en"], "back_top": BACK_TOP["en"],
        "nav_languages": "Languages", "nav_features": "Features", "nav_docs": "Guides", "nav_install": "Install", "nav_versions": "Versions", "nav_download": "Downloads",
        "search": "Search", "search_title": "Search the site", "search_placeholder": "Search docs, annotations, protocols…", "search_hint": "Type a keyword to search every page", "search_empty": "No matching content", "search_loading": "Loading search index…", "search_results": "results", "search_close": "Close search", "search_shortcut": "Press / to search", "search_error": "Failed to load the search index",
        "github": "GitHub", "home": "Home", "docs": "Usage guides", "read_guide": "Read the guide", "open_docs": "Open the guides",
        "hero_kicker": "Apidoc / PHP · Go · Rust",
        "hero_title": 'One API docs layer.<br><span class="mark">Three languages</span>.',
        "hero_sub": "Declare docs next to your handlers and get a browsable, debuggable, exportable API portal. PHP, Go and Rust share one document model and one static UI.",
        "choose_language": "Choose a language", "read_guides": "Read the guides",
        "stats_languages": "backend languages", "stats_adapters": "framework adapters", "stats_ui": "shared docs UI", "stats_pets": "pet moods",
        "intro_title": "One project family, one documentation experience.",
        "intro_p1": "Apidoc turns API docs from hand-written Markdown into declarations next to your code. PHP uses PHP 8 attributes, Go uses typed structs, and Rust uses proc macros. All three share one document model, live debugging and the same static front-end, and all support protocol annotations. All three execute server-side debug and parse definitions or IDL; Go and Rust can also serve the same Vue UI build directly.",
        "intro_p2": "The PHP edition started from <a href='https://github.com/HGthecode/apidoc-php' target='_blank' rel='noopener'>HGthecode/apidoc-php</a> (<a href='https://packagist.org/packages/hg/apidoc' target='_blank' rel='noopener'>hg/apidoc</a>). Go, Rust and apidoc-ui are maintained by erikwang2013. Each language keeps its native setup while the documentation experience stays consistent.",
        "intro_source": "From declaration to delivery, all three languages follow the same documentation pipeline.",
        "intro_caption": "Project family social preview. The pet and annotation code.",
        "languages_title": "Pick your language first.",
        "languages_sub": "One documentation workflow, different declaration mechanisms, framework adapters and build times. Every language has its own guide.",
        "ui_title": "apidoc-ui · shared documentation front-end",
        "ui_sub": "One static documentation UI that discovers PHP, Go and Rust through UIC-1 capability negotiation and gates debug, sharing, cache and generator entries per backend.",
        "ui_note": "Set the backend URL and BACKEND type in config.js; capabilities hide unimplemented features and explain why.",
        "compare_title": "One endpoint, three ways.",
        "compare_sub": "Keep your stack. Declare routes and docs in the language you already use; Apidoc handles generation, debugging and delivery.",
        "features_title": "One documentation experience, native in each.",
        "features_sub": "Live debug, auth, exports and the shared UI follow one workflow; see each guide for exact capabilities.",
        "docs_title": "The usage guides are the core of this site.",
        "docs_sub": "Each guide covers installation, rules, complete examples, common scenarios and troubleshooting. Pick your stack, then go deep.",
        "adapters_title": "16 framework adapters across mainstream servers.",
        "adapters_sub": "6 for PHP, 8 for Go and 2 for Rust. One document model, thin native adapters.",
        "install_title": "Pick a language and start.",
        "install_sub": "The minimum install command for each stack. Framework setup, config and complete examples live in the guides.",
        "install_note": "Every guide starts from a minimal runnable example, then covers annotation rules, scenarios and troubleshooting.",
        "versions_title": "Current versions",
        "versions_sub": "Full changelogs and release assets live on each repository's Releases page; all four editions implement UIC-1, at UI 3.4.4 / PHP 1.3.4 / Go 1.1.3 / Rust 2.2.2.",
        "release_notes": "View Releases",
        "pets_title": "The project pet, twelve moods.",
        "pets_sub": "It is a walking documentation page. Every expression is a standalone SVG with its own motion, honoring prefers-reduced-motion.",
        "pets_license": "The project pet and expressions are visual assets owned by the author. Commercial use requires permission. See ASSETS-LICENSE.md.",
        "download_title": 'Bring Apidoc to<br class="br-mobile"> your stack.',
        "download_sub": "Get it from Packagist, Go modules, crates.io or GitHub. All three backends share one documentation UI.",
        "download_docs": "Open the guides", "download_github": "GitHub",
        "footer_tagline": "API documentation for PHP, Go and Rust.",
        "footer_guides": "Guides", "footer_projects": "Projects", "footer_about": "About",
        "footer_assets": "Visual assets are owned by the author. Commercial use requires permission.",
        "footer_license": "MIT License", "footer_made": "Maintained by erik", "reference_label": "Upstream",
        "docs_hub_title": "API Documentation Guides", "docs_hub_sub": "Four implementations, one documentation workflow. Choose a language and go from install to rules, scenarios and troubleshooting.",
        "docs_hub_seo_title": "Apidoc Guides · PHP, Go and Rust API Documentation",
        "docs_hub_meta_description": "Four implementations, one workflow. Choose PHP, Go, Rust or apidoc-ui, from install and annotation rules to protocol debugging and troubleshooting.",
        "faq_title": "Frequently asked questions", "faq_sub": "Common questions about Apidoc.",
        "docs_hub_meta": "PHP · Go · Rust · UI",
        "workflow_title": "From declaration to delivery, in five steps.", "workflow_sub": "Whichever language you use, docs follow the same path into production.",
        "workflow_steps": ["Declare", "Browse", "Debug", "Export", "Deploy"],
        "compare_table_title": "Core concepts at a glance", "compare_table_sub": "How the same job is implemented in each language.",
        "compare_headers": ["Concept", "PHP", "Go", "Rust"],
        "compare_rows": [
            ["Declaration", "PHP 8 attributes", "Typed Doc structs", "Attribute macros"],
            ["Docs built at", "Runtime controller scan", "Route registration", "Compile time, static registry"],
            ["UIC-1 contract", "Complete", "Complete", "Complete"],
            ["Framework adapters", "6", "8", "axum / actix-web"],
            ["Debug / Mock", "Yes / rule expressions", "Built-in UI / generated by type", "Yes / 15 fake rules"],
            ["Protocol debug", "27 drivers, browser + relay", "@protocol + server executors", "45 protocols, browser + executors"],
            ["Protocol definitions", "9 formats", "9 formats", "9 formats"],
            ["Auth", "Global and app passwords", "Cookie session + app token", "HMAC-SHA256 token"],
            ["Exports", "JSON / TS / Swagger / share", "JSON / TS", "Markdown / TS / Swagger / AsyncAPI / share"],
        ],
        "docs_next": "Continue", "docs_source": "View source", "docs_version": "Version", "docs_install": "Install",
        "docs_back": "Back to guides", "docs_help": "Need help?", "docs_help_text": "Open a GitHub Issue, or read the repository README first.", "docs_issue": "Open an Issue",
        "docs_toc": "On this page",
        "docs_next_title": "Other language guides",
        "footer_language": "Language",
        "donate_kicker": "Support the project",
        "donate_title": "Enjoying Apidoc? Buy me a coffee.",
        "donate_sub": "Your support funds documentation upkeep and future development.",
        "donate_wechat": "WeChat",
        "donate_alipay": "Alipay",
        "donate_wechat_alt": "WeChat donation QR code",
        "donate_alipay_alt": "Alipay donation QR code",
        "donate_wechat_hint": "Scan with WeChat",
        "donate_alipay_hint": "Scan with Alipay",
        "donate_dialog_kicker": "Scan to support",
        "donate_close": "Close",
    },
}

FEATURE_CARDS = [
    {"span": "card-wide", "icon": "terminal", "visual": "response", "pet": "smile.svg"},
    {"span": "card-debug", "icon": "spark", "visual": "mock"},
    {"span": "card-mock", "icon": "layers", "visual": "versions"},
    {"span": "card-versions", "icon": "shield", "visual": "auth"},
    {"span": "card-ts", "icon": "file-code", "visual": "formats"},
    {"span": "card-md", "icon": "wand", "visual": "codegen"},
    {"span": "card-gen", "icon": "layout", "visual": "ui"},
    {"span": "card-security", "icon": "shield", "visual": "security"},
    {"span": "card-share", "icon": "share", "visual": "pipeline", "pet": "knocking.svg"},
]

FEATURE_TEXT = {
    "zh": [
        ("任意协议调试", "三种语言都支持协议注解。HTTP/WebSocket/SSE 由浏览器直连；PHP、Go 与 Rust 都提供服务端受控执行器，Go 按构建标签编译、只声明已编译的协议，Rust 按 feature 生成能力列表。中继默认关闭。"),
        ("Mock 数据", "字段级 Mock 示例。PHP 支持规则表达式，Go 按类型生成，Rust 提供 15 条 fake 规则。"),
        ("多应用 / 多版本", "一套文档管理多个应用与版本，按应用树切换；接口归属与访问密码可以独立配置。"),
        ("鉴权与缓存", "全局密码与应用独立密码；文档缓存、ETag/304 与常量时间比较，读接口本机处理 P95 < 10ms。"),
        ("统一导出", "JSON、TypeScript、Markdown、Swagger/OpenAPI 等格式按语言提供；请求与响应可直接交给前端和测试。"),
        ("代码生成", "PHP 与 Rust 提供配置/模板驱动的代码生成；Go 侧重文档导出与注释解析。"),
        ("共享文档 UI", "apidoc-ui 通过 UIC-1 自动识别 PHP、Go、Rust，并按能力矩阵显示协议面板、分享、缓存与生成器入口。"),
        ("安全边界", "HMAC 令牌、CORS 白名单、路径与标识符校验；协议中继还限制目标、鉴权、速率、超时与字节数。"),
        ("从声明到交付", "声明、浏览、调试、导出、部署沿同一条路径完成；三种语言都能解析 proto、WSDL/XSD、GraphQL、OpenAPI、AsyncAPI、JSON Schema、JSON-RPC、XML-RPC、OData EDMX 共 9 种本地定义。"),
    ],
    "en": [
        ("Arbitrary protocol debug", "All three editions support protocol annotations. HTTP, WebSocket and SSE connect from the browser; PHP, Go and Rust all provide controlled server executors. Go gates them by build tag and advertises only compiled protocols; Rust derives capabilities from compiled features. The relay is off by default."),
        ("Mock data", "Field-level Mock examples. PHP supports rule expressions, Go generates values by type, and Rust ships 15 fake rules."),
        ("Apps and versions", "Manage multiple apps and versions in one portal, switch by the app tree, and scope access passwords per app."),
        ("Auth and caching", "Global and per-app passwords, document caching, ETag/304 and constant-time comparison, with local read-path P95 under 10 ms."),
        ("Unified exports", "JSON, TypeScript, Markdown and Swagger/OpenAPI are available per language. Hand request and response shapes to front-end and QA."),
        ("Code generation", "PHP and Rust provide template-driven code generation; Go focuses on exports and comment parsing."),
        ("Shared docs UI", "apidoc-ui discovers PHP, Go and Rust through UIC-1 and gates protocol panels, sharing, cache and generator entries from the capability matrix."),
        ("Security boundary", "HMAC tokens, CORS allowlists and path/identifier validation. Protocol relays also restrict targets, auth, rate, timeout and bytes."),
        ("From declaration to delivery", "Declare, browse, debug, export and deploy on one path. All three languages parse 9 local definition formats: proto, WSDL/XSD, GraphQL, OpenAPI, AsyncAPI, JSON Schema, JSON-RPC, XML-RPC and OData EDMX."),
    ],
}

PIPELINE = {
    "zh": ["声明", "浏览", "调试", "导出", "部署"],
    "en": ["Declare", "Browse", "Debug", "Export", "Deploy"],
}


ITERATION = {
    "zh": [("声明", "在代码旁写注解"), ("浏览", "文档自动生成"), ("调试", "在线请求与 Mock"), ("导出", "JSON / TS / Swagger")],
    "en": [("Declare", "annotations next to code"), ("Browse", "docs generated automatically"), ("Debug", "live requests and Mock"), ("Export", "JSON / TS / Swagger")],
}

HEADER_ICONS = {
    "terminal": "i-terminal", "spark": "i-spark", "layers": "i-layers", "shield": "i-shield",
    "formats": "i-file-code", "wand": "i-wand", "ui": "i-layout", "pipeline": "i-share",
}

SPRITE = """<svg class="icon-sprite" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg">
  <symbol id="i-arrow" viewBox="0 0 20 20"><path d="M3 10h13M11 5l5 5-5 5"/></symbol>
  <symbol id="i-external" viewBox="0 0 20 20"><path d="M8 4h8v8M16 4L4 16"/></symbol>
  <symbol id="i-search" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></symbol>
  <symbol id="i-code" viewBox="0 0 24 24"><path d="M8 6l-5 6 5 6M16 6l5 6-5 6"/></symbol>
  <symbol id="i-terminal" viewBox="0 0 24 24"><path d="M3 5h18v14H3zM6 9l3 3-3 3M12 15h5"/></symbol>
  <symbol id="i-spark" viewBox="0 0 24 24"><path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M18 6l-2.5 2.5M8.5 15.5L6 18"/></symbol>
  <symbol id="i-layers" viewBox="0 0 24 24"><path d="M12 3l9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5"/></symbol>
  <symbol id="i-file-code" viewBox="0 0 24 24"><path d="M6 3h8l4 4v14H6zM14 3v5h4M10 12l-2 2 2 2M14 12l2 2-2 2"/></symbol>
  <symbol id="i-file-text" viewBox="0 0 24 24"><path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6M9 16h6"/></symbol>
  <symbol id="i-list" viewBox="0 0 24 24"><path d="M4 6h16M4 12h10M4 18h7"/></symbol>
  <symbol id="i-wand" viewBox="0 0 24 24"><path d="M15 4l5 5M13 6l5 5M4 20L14 10M6 4l1.5 3L11 8.5 7.5 10 6 13l-1.5-3L1 8.5 4.5 7 6 4Z"/></symbol>
  <symbol id="i-shield" viewBox="0 0 24 24"><path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3ZM9 12l2 2 4-4"/></symbol>
  <symbol id="i-share" viewBox="0 0 24 24"><path d="M4 12v7h16v-7M12 3v13M8 7l4-4 4 4"/></symbol>
  <symbol id="i-download" viewBox="0 0 24 24"><path d="M12 3v12M7 10l5 5 5-5M4 20h16"/></symbol>
  <symbol id="i-check" viewBox="0 0 20 20"><path d="M4 10l4 4 8-8"/></symbol>
  <symbol id="i-globe" viewBox="0 0 24 24"><path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM3 12h18M12 3c2.5 2.5 4 5.5 4 9s-1.5 6.5-4 9c-2.5-2.5-4-5.5-4-9s1.5-6.5 4-9Z"/></symbol>
  <symbol id="i-book" viewBox="0 0 24 24"><path d="M4 5a3 3 0 0 1 3-3h13v18H7a3 3 0 0 0-3 3V5ZM4 20a3 3 0 0 1 3-3h13"/></symbol>
  <symbol id="i-layout" viewBox="0 0 24 24"><path d="M3 4h18v16H3zM3 9h18M9 9v11"/></symbol>
  <symbol id="i-rocket" viewBox="0 0 24 24"><path d="M14 4c3-2 6-1 6-1s1 3-1 6l-6 6-4-4 5-7ZM8 15l-3 3M10 17l-2 3M7 14l-3 2"/></symbol>
</svg>"""


def link(current: str, target: str) -> str:
    return posixpath.relpath(target, posixpath.dirname(current) or ".")


def root_prefix(current: str) -> str:
    depth = len([part for part in posixpath.dirname(current).split("/") if part])
    return "" if depth == 0 else "../" * depth


def lang_alt(current: str, lang: str) -> str:
    if current.startswith("en/"):
        return current[3:]
    return "en/" + current


def lang_urls(current: str) -> tuple[str, str]:
    base = current[3:] if current.startswith("en/") else current
    return base, "en/" + base


def asset(current: str, path: str) -> str:
    return link(current, "assets/" + path)


def canonical_url(rel_path: str) -> str:
    """Absolute canonical URL for a generated file (directory index -> trailing slash)."""
    path = "/" + rel_path
    if path.endswith("/index.html"):
        path = path[: -len("index.html")]
    return SITE_URL + path


def donate_image(current: str, kind: str) -> str:
    rel_path = DONATE_IMAGES[kind]
    if not (ROOT / rel_path).is_file():
        raise FileNotFoundError(f"Missing donation image: {rel_path}")
    return asset(current, rel_path[len("assets/") :])


def jsonld_script(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f'<script type="application/ld+json">{payload}</script>'


def person_node() -> dict:
    return {
        "@type": "Person",
        "@id": SITE_URL + "/#person",
        "name": "erik",
        "url": "https://erik.xyz",
        "sameAs": ["https://github.com/erikwang2013"],
    }


def organization_node() -> dict:
    return {
        "@type": "Organization",
        "@id": SITE_URL + "/#organization",
        "name": "Apidoc",
        "url": SITE_URL + "/",
        "description": "Open-source API documentation for PHP, Go and Rust.",
        "logo": {
            "@type": "ImageObject",
            "url": SITE_URL + "/assets/img/apidoc-pet.svg",
        },
        "sameAs": ["https://github.com/erikwang2013"],
        "founder": {"@id": SITE_URL + "/#person"},
    }


def website_node() -> dict:
    return {
        "@type": "WebSite",
        "@id": SITE_URL + "/#website",
        "url": SITE_URL + "/",
        "name": "Apidoc",
        "description": "API documentation for PHP, Go and Rust.",
        "inLanguage": ["zh-CN", "en"],
        "publisher": {"@id": SITE_URL + "/#organization"},
    }


def breadcrumb_node(
    current: str, trail: list[tuple[str, str]]
) -> dict:
    return {
        "@type": "BreadcrumbList",
        "@id": canonical_url(current) + "#breadcrumb",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": index + 1,
                "name": name,
                "item": url,
            }
            for index, (name, url) in enumerate(trail)
        ],
    }


def page_lastmod(rel_path: str) -> str:
    source = HERE / "build.py"
    if rel_path.endswith(".html") and "/" in rel_path and not rel_path.endswith(
        "index.html"
    ):
        lang = "en" if rel_path.startswith("en/") else "zh"
        slug = rel_path.rsplit("/", 1)[-1].removesuffix(".html")
        source = HERE / "content" / lang / f"{slug}.md"
    if source.is_file():
        return datetime.date.fromtimestamp(source.stat().st_mtime).isoformat()
    return datetime.date.today().isoformat()


def lang_alternates(rel_path: str) -> list[tuple[str, str]]:
    base, english = lang_urls(rel_path)
    zh_url = canonical_url(base)
    en_url = canonical_url(english)
    return [("zh-CN", zh_url), ("en", en_url), ("x-default", zh_url)]


def site_pages() -> list[str]:
    pages: list[str] = []
    for lang in LANGS:
        pages.append(HOME_REL[lang])
        pages.append(DOCS_HUB_REL[lang])
        pages.extend(f"{DOCS_PREFIX[lang]}{slug}.html" for slug in SLUGS)
    return pages


def page_image(rel_path: str) -> tuple[str, str] | None:
    if rel_path in HOME_REL.values():
        lang = "en" if rel_path.startswith("en/") else "zh"
        return HOME_IMAGE[lang], SITE_IMAGE_ALT[lang]
    if rel_path in DOCS_HUB_REL.values():
        return None
    lang = "en" if rel_path.startswith("en/") else "zh"
    slug = rel_path.rsplit("/", 1)[-1].removesuffix(".html")
    doc = DOCS.get(slug)
    if doc:
        return doc["image"][lang], doc["image_alt"][lang]
    return None


class SearchPageParser(HTMLParser):
    """Extract page title and H2/H3 sections from a generated page's main content."""

    SKIP_TAGS = {"script", "style", "svg", "button", "pre"}
    SKIP_CLASSES = {
        "docs-breadcrumb", "docs-badges", "docs-actions", "docs-meta",
        "docs-sidebar", "docs-toc", "docs-toc-mobile", "docs-next", "docs-help",
    }
    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
                 "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_main = False
        self.skip_depth = 0
        self.page_title = ""
        self.sections: list[dict[str, str]] = []
        self.heading = ""
        self.heading_id = ""
        self.heading_text: list[str] = []
        self.section_title = ""
        self.section_id = ""
        self.text: list[str] = []

    @staticmethod
    def clean(parts: list[str]) -> str:
        return re.sub(r"\s+", " ", " ".join(parts)).strip()

    def flush_section(self) -> None:
        text = self.clean(self.text)[:4000]
        if self.section_title or text:
            self.sections.append({
                "id": self.section_id,
                "title": self.section_title,
                "text": text,
            })
        self.section_title = ""
        self.section_id = ""
        self.text = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.skip_depth:
            if tag not in self.VOID_TAGS:
                self.skip_depth += 1
            return
        if tag == "main" and dict(attrs).get("id") == "main":
            self.in_main = True
            return
        if not self.in_main:
            return
        classes = set((dict(attrs).get("class") or "").split())
        if tag in self.SKIP_TAGS or classes & self.SKIP_CLASSES:
            self.skip_depth = 1
            return
        if tag in ("h1", "h2", "h3"):
            if tag != "h1":
                self.flush_section()
            self.heading = tag
            self.heading_id = dict(attrs).get("id", "") or ""
            self.heading_text = []

    def handle_endtag(self, tag: str) -> None:
        if self.skip_depth:
            if tag not in self.VOID_TAGS:
                self.skip_depth -= 1
            return
        if not self.in_main:
            return
        if tag == self.heading:
            text = self.clean(self.heading_text)
            if tag == "h1":
                self.page_title = text
            else:
                self.section_title = text
                self.section_id = self.heading_id
            self.heading = ""
            self.heading_text = []
        elif tag == "main":
            self.flush_section()
            self.in_main = False

    def handle_data(self, data: str) -> None:
        if not self.in_main or self.skip_depth:
            return
        if self.heading:
            self.heading_text.append(data)
        else:
            self.text.append(data)


def build_search_index() -> None:
    pages: list[dict] = []
    for rel_path in site_pages():
        path = ROOT / rel_path
        if not path.is_file():
            continue
        parser = SearchPageParser()
        parser.feed(path.read_text(encoding="utf-8"))
        title = parser.page_title
        if rel_path in HOME_REL.values():
            title = "Apidoc · API 文档" if rel_path == HOME_REL["zh"] else "Apidoc · API docs"
        elif rel_path in DOCS_HUB_REL.values():
            title = "Apidoc 文档中心" if rel_path == DOCS_HUB_REL["zh"] else "Apidoc Guides"
        elif not title:
            title = "Apidoc"
        pages.append({
            "lang": "en" if rel_path.startswith("en/") else "zh",
            "url": rel_path,
            "title": title,
            "sections": parser.sections,
        })
    write(
        "assets/search-index.json",
        json.dumps({"pages": pages}, ensure_ascii=False, separators=(",", ":")),
    )


def lexer_for(language: str):
    try:
        options = {"stripall": True}
        if language == "php":
            options["startinline"] = True
        return get_lexer_by_name(language, **options)
    except ClassNotFound:
        return TextLexer(stripall=True)


def code_window(code: str, language: str, filename: str, cid: str, lang: str, extra: str = "") -> str:
    inner = highlight(code.strip("\n"), lexer_for(language), HtmlFormatter(nowrap=True))
    return (
        f'<div class="code-window {extra}">'
        '<div class="code-bar"><span class="code-dots" aria-hidden="true"><i></i><i></i><i></i></span>'
        f'<span>{html.escape(filename)}</span>'
        f'<button class="copy-btn" type="button" data-copy="{cid}">{UI[lang]["copy"]}</button></div>'
        f'<pre><code id="{cid}">{inner}</code></pre></div>'
    )


def command_box(cid: str, command: str, lang: str) -> str:
    return (
        f'<div class="command-box"><code id="{cid}">{html.escape(command)}</code>'
        f'<button class="copy-btn copy-btn--light" type="button" data-copy="{cid}">{UI[lang]["copy"]}</button></div>'
    )


def icon(name: str, extra: str = "") -> str:
    return f'<svg class="icon {extra}" aria-hidden="true"><use href="#{name}"></use></svg>'


def docs_url(current: str, lang: str, slug: str) -> str:
    return link(current, f"{DOCS_PREFIX[lang]}{slug}.html")


def docs_hub_url(current: str, lang: str) -> str:
    return link(current, f"{DOCS_PREFIX[lang]}index.html")


def home_url(current: str, lang: str) -> str:
    return link(current, "index.html" if lang == "zh" else "en/index.html")


def alternate_url(current: str, lang: str) -> str:
    return link(current, lang_alt(current, lang))


def render_header(lang: str, current: str, active: str) -> str:
    home = home_url(current, lang)
    docs = docs_hub_url(current, lang)
    nav = [
        ("home", home, UI[lang]["home"]),
        ("languages", f"{home}#languages", UI[lang]["nav_languages"]),
        ("features", f"{home}#features", UI[lang]["nav_features"]),
        ("docs", docs, UI[lang]["nav_docs"]),
        ("install", f"{home}#install", UI[lang]["nav_install"]),
        ("versions", f"{home}#versions", UI[lang]["nav_versions"]),
        ("download", f"{home}#download", UI[lang]["nav_download"]),
    ]
    nav_html = "".join(
        f'<a href="{href}"{" class=\"is-active\"" if key == active else ""}>{label}</a>'
        for key, href, label in nav
    )
    alt = alternate_url(current, lang)
    alt_lang = OTHER[lang]
    current_label = "中文" if lang == "zh" else "EN"
    alt_label = "EN" if lang == "zh" else "中文"
    alt_hreflang = "en" if lang == "zh" else "zh-CN"
    alt_lang_attr = "en" if lang == "zh" else "zh-CN"
    return f'''<header class="site-header" id="top">
  <div class="wrap header-inner">
    <a class="brand" href="{home}" aria-label="Apidoc">
      <img src="{asset(current, "img/apidoc-pet.svg")}" width="38" height="38" alt="">
      <span class="brand-name">Apidoc <span class="brand-tag">API</span></span>
    </a>
    <div class="lang-switch" aria-label="{UI[lang]['footer_language']}">
      <span class="is-active" aria-current="true">{current_label}</span>
      <a href="{alt}" hreflang="{alt_hreflang}" lang="{alt_lang_attr}">{alt_label}</a>
    </div>
    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav">
      <span class="nav-toggle-bars" aria-hidden="true"></span>
      <span class="sr-only">{UI[lang]['menu_open']}</span>
    </button>
    <nav class="site-nav" id="site-nav" aria-label="Main navigation">
      {nav_html}
      <a class="nav-mobile-only" href="https://github.com/erikwang2013" target="_blank" rel="noopener">{UI[lang]['github']} {icon('i-external', 'icon-xs')}</a>
    </nav>
    <button class="search-toggle" type="button" data-search-open aria-haspopup="dialog" aria-controls="search-dialog" aria-label="{UI[lang]['search']}" title="{UI[lang]['search_shortcut']}">
      {icon('i-search')}<span class="search-toggle-label">{UI[lang]['search']}</span><kbd>/</kbd>
    </button>
    <a class="header-cta" href="https://github.com/erikwang2013" target="_blank" rel="noopener">
      {UI[lang]['github']} {icon('i-external', 'icon-xs')}
    </a>
  </div>
</header>'''


def render_search(lang: str) -> str:
    t = UI[lang]
    return f'''<dialog class="search-dialog" id="search-dialog" aria-labelledby="search-title"
  data-empty="{html.escape(t['search_empty'], quote=True)}"
  data-loading="{html.escape(t['search_loading'], quote=True)}"
  data-error="{html.escape(t['search_error'], quote=True)}"
  data-results="{html.escape(t['search_results'], quote=True)}">
  <div class="search-panel">
    <div class="search-bar">
      {icon('i-search', 'search-bar-icon')}
      <input class="search-input" id="search-input" type="search" autocomplete="off" spellcheck="false" role="combobox" aria-autocomplete="list" aria-controls="search-results" placeholder="{html.escape(t['search_placeholder'], quote=True)}" aria-label="{html.escape(t['search_placeholder'], quote=True)}">
      <kbd class="search-kbd">/</kbd>
      <button class="search-close" type="button" aria-label="{html.escape(t['search_close'], quote=True)}" title="{html.escape(t['search_close'], quote=True)}">&times;</button>
    </div>
    <h2 class="sr-only" id="search-title">{html.escape(t['search_title'])}</h2>
    <p class="search-hint" id="search-hint">{html.escape(t['search_hint'])}</p>
    <div class="search-results" id="search-results" role="listbox" aria-label="{html.escape(t['search_title'], quote=True)}"></div>
    <p class="search-status" id="search-status" role="status" aria-live="polite"></p>
  </div>
</dialog>'''


def render_footer(lang: str, current: str) -> str:
    docs_links = "".join(
        f'<a href="{docs_url(current, lang, slug)}">{html.escape(DOCS[slug]["title"][lang])}</a>'
        for slug in SLUGS
    )
    project_links = "".join(
        f'<a href="{DOCS[slug]["repo"]}" target="_blank" rel="noopener">{DOCS[slug]["label"]} {icon("i-external", "icon-xs")}</a>'
        for slug in SLUGS
    )
    alt = alternate_url(current, lang)
    alt_label = "English" if lang == "zh" else "中文"
    donate = f'''<section class="donate" aria-labelledby="donate-title">
  <div class="wrap donate-inner">
    <div class="donate-copy">
      <p class="donate-kicker">{UI[lang]['donate_kicker']}</p>
      <h2 id="donate-title">{UI[lang]['donate_title']}</h2>
      <p>{UI[lang]['donate_sub']}</p>
    </div>
    <div class="donate-codes">
      <button class="donate-code donate-wechat" type="button" data-donate="wechat" data-donate-src="{donate_image(current, 'wechat')}" data-donate-label="{UI[lang]['donate_wechat']}" data-donate-hint="{UI[lang]['donate_wechat_hint']}" data-donate-alt="{UI[lang]['donate_wechat_alt']}" aria-haspopup="dialog" aria-controls="donate-dialog">
        <img src="{donate_image(current, 'wechat')}" width="386" height="489" loading="lazy" decoding="async" alt="">
        <span>{UI[lang]['donate_wechat']}</span>
      </button>
      <button class="donate-code donate-alipay" type="button" data-donate="alipay" data-donate-src="{donate_image(current, 'alipay')}" data-donate-label="{UI[lang]['donate_alipay']}" data-donate-hint="{UI[lang]['donate_alipay_hint']}" data-donate-alt="{UI[lang]['donate_alipay_alt']}" aria-haspopup="dialog" aria-controls="donate-dialog">
        <img src="{donate_image(current, 'alipay')}" width="412" height="516" loading="lazy" decoding="async" alt="">
        <span>{UI[lang]['donate_alipay']}</span>
      </button>
    </div>
  </div>
</section>
<dialog class="donate-dialog" id="donate-dialog" aria-labelledby="donate-dialog-title">
  <form method="dialog" class="donate-dialog-card">
    <button class="donate-dialog-close" type="submit" aria-label="{UI[lang]['donate_close']}" title="{UI[lang]['donate_close']}">&times;</button>
    <p class="donate-dialog-kicker">{UI[lang]['donate_dialog_kicker']}</p>
    <h2 id="donate-dialog-title">{UI[lang]['donate_wechat']}</h2>
    <img class="donate-dialog-img" id="donate-dialog-img" src="{donate_image(current, 'wechat')}" alt="{UI[lang]['donate_wechat_alt']}" width="386" height="489" loading="lazy" decoding="async">
    <p class="donate-dialog-hint" id="donate-dialog-hint">{UI[lang]['donate_wechat_hint']}</p>
  </form>
</dialog>'''
    return f'''<footer class="site-footer">
  <div class="wrap footer-grid">
    <div class="footer-brand">
      <img src="{asset(current, "img/pet/coquettish.svg")}" width="64" height="64" alt="" aria-hidden="true">
      <div><strong>Apidoc</strong><p>{UI[lang]['footer_tagline']}</p></div>
    </div>
    <nav class="footer-col" aria-label="{UI[lang]['footer_guides']}">
      <h2>{UI[lang]['footer_guides']}</h2>
      {docs_links}
      <a href="{docs_hub_url(current, lang)}">{UI[lang]['docs']}</a>
    </nav>
    <nav class="footer-col" aria-label="{UI[lang]['footer_projects']}">
      <h2>{UI[lang]['footer_projects']}</h2>
      {project_links}
    </nav>
    <div class="footer-col">
      <h2>{UI[lang]['footer_about']}</h2>
      <a href="https://erik.xyz" target="_blank" rel="noopener">艾瑞可 erik</a>
      <a href="https://beian.miit.gov.cn" target="_blank" rel="noopener">粤ICP备2020136226号-8</a>
      <a href="mailto:erik@erik.xyz">erik@erik.xyz</a>
      <a href="https://github.com/HGthecode/apidoc-php" target="_blank" rel="noopener">{UI[lang]['reference_label']} HGthecode/apidoc-php</a>
      <a href="https://packagist.org/packages/hg/apidoc" target="_blank" rel="noopener">hg/apidoc</a>
      <a href="{alt}" hreflang="{OTHER[lang]}" lang="{OTHER[lang]}">{alt_label}</a>
    </div>
  </div>
  {donate}
  <div class="wrap footer-bottom">
    <p>© 2026 erik. Apidoc. {UI[lang]['footer_license']}.</p>
    <p>{UI[lang]['footer_assets']} <a href="https://github.com/erikwang2013/apidoc-php/blob/main/ASSETS-LICENSE.md" target="_blank" rel="noopener">ASSETS-LICENSE.md</a></p>
  </div>
</footer>'''


SHELL = Template('''<!doctype html>
<html lang="$html_lang">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>$title</title>
  <meta name="description" content="$description">
  <meta name="theme-color" content="#f7f6fc">
  <link rel="icon" href="${root}assets/img/apidoc-pet.svg" type="image/svg+xml">
  <link rel="preload" href="${root}assets/img/apidoc-pet.svg" as="image">
  <link rel="stylesheet" href="${root}assets/css/style.css?v=$asset_version">
  <link rel="canonical" href="$canonical">
  <meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">
  <meta name="author" content="erik">
  <link rel="alternate" hreflang="zh-CN" href="$alt_zh">
  <link rel="alternate" hreflang="en" href="$alt_en">
  <link rel="alternate" hreflang="x-default" href="$x_default">
  <noscript>
    <style>
      .nav-toggle { display: none !important; }
      .site-nav { position: static !important; display: flex !important; flex-wrap: wrap; opacity: 1 !important; visibility: visible !important; transform: none !important; padding: 0 !important; border: 0 !important; background: transparent !important; box-shadow: none !important; margin-left: auto; }
      @media (max-width: 960px) {
        .header-inner { flex-wrap: wrap; padding-block: 10px; }
        .site-nav { width: 100%; margin: 6px 0 0; }
      }
    </style>
  </noscript>
  <meta property="og:type" content="$og_type">
  <meta property="og:title" content="$title">
  <meta property="og:description" content="$description">
  <meta property="og:url" content="$canonical">
  <meta property="og:image" content="$og_image">
  <meta property="og:image:type" content="image/png">
  <meta property="og:image:width" content="1280">
  <meta property="og:image:height" content="640">
  <meta property="og:image:alt" content="$og_image_alt">
  <meta property="og:site_name" content="Apidoc">
  <meta property="og:locale" content="$og_locale">
  <meta property="og:locale:alternate" content="$og_locale_alt">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="$title">
  <meta name="twitter:description" content="$description">
  <meta name="twitter:image" content="$og_image">
  <meta name="twitter:image:alt" content="$og_image_alt">
  $extra_head
</head>
<body data-copy-label="$copy" data-copied-label="$copied" data-menu-open="$menu_open" data-menu-close="$menu_close" data-root="$root" data-page="$page" data-search-version="$search_version">
  <a class="skip-link" href="#main">$skip</a>
  $sprite
  $header
  $search
  <main id="main">
  $body
  </main>
  $footer
  <button class="to-top" id="to-top" type="button" aria-label="$back_top" title="$back_top" data-label="$back_top" data-cute="$cute">
    <svg class="to-top-ring" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="30"></circle></svg>
    <img class="to-top-pet" src="${root}assets/img/apidoc-pet.svg" width="48" height="48" alt="">
  </button>
  <script src="${root}assets/js/main.js?v=$asset_version" defer></script>
</body>
</html>''')


def page_shell(lang: str, current: str, body: str, title: str, description: str, extra_head: str = "", og_type: str = "website") -> str:
    root = root_prefix(current)
    alt_zh, alt_en = lang_urls(current)
    return SHELL.substitute(
        html_lang=HTML_LANG[lang],
        title=html.escape(title, quote=False),
        description=html.escape(description, quote=True),
        root=root,
        page=current,
        search_version=SEARCH_VERSION,
        asset_version=ASSET_VERSION,
        canonical=canonical_url(current),
        alt_zh=canonical_url(alt_zh),
        alt_en=canonical_url(alt_en),
        x_default=canonical_url(alt_zh),
        og_type=og_type,
        og_locale="zh_CN" if lang == "zh" else "en_US",
        og_locale_alt="en_US" if lang == "zh" else "zh_CN",
        og_image=SITE_URL + "/" + ("assets/img/php/social-preview-en.png" if lang == "en" else "assets/img/social-preview.png"),
        og_image_alt=html.escape(SITE_IMAGE_ALT[lang], quote=True),
        extra_head=extra_head,
        copy=UI[lang]["copy"],
        copied=UI[lang]["copied"],
        menu_open=UI[lang]["menu_open"],
        menu_close=UI[lang]["menu_close"],
        skip="跳到主要内容" if lang == "zh" else "Skip to main content",
        sprite=SPRITE,
        header=render_header(lang, current, "home" if current in ("index.html", "en/index.html") else "docs"),
        search=render_search(lang),
        body=body,
        footer=render_footer(lang, current),
        back_top=UI[lang]["back_top"],
        cute=asset(current, "img/pet/cute.svg"),
    )


# ---------------------------------------------------------------------------
# Home page
# ---------------------------------------------------------------------------

def feature_card(lang: str, current: str, index: int, card: dict) -> str:
    title, desc = FEATURE_TEXT[lang][index]
    visual = card["visual"]
    visual_html = ""
    if visual == "response":
        visual_html = f'''<div class="response-stack"><div class="response-line"><span class="status-pill">200 OK</span><span class="response-time">{'示例响应' if lang == 'zh' else 'sample response'}</span></div><div class="mini-json">{{ "code": 0, "data": {{ "id": 1024 }} }}</div></div>'''
    elif visual == "mock":
        visual_html = '''<div class="mock-list"><div><code>nickname</code><span>"erik"</span></div><div><code>email</code><span>"fake:email"</span></div><div><code>id</code><span>1024</span></div></div>'''
    elif visual == "versions":
        visual_html = '''<div class="version-list"><span><b>api</b> v1</span><span><b>admin</b> v2</span><span><b>open</b> v3</span></div>'''
    elif visual == "auth":
        visual_html = '''<div class="security-row"><code>password</code><span>******</span></div>'''
    elif visual == "formats":
        visual_html = '''<div class="gen-list"><span>JSON</span><span>TypeScript</span><span>Markdown</span><span>Swagger</span></div>'''
    elif visual == "codegen":
        visual_html = '''<div class="gen-list"><span>API file</span><span>Handler</span><span>SQL</span></div>'''
    elif visual == "ui":
        visual_html = f'''<div class="ui-mini"><img src="{asset(current, "img/ui/apidoc-icon.svg")}" width="28" height="28" alt=""><span>apidoc-ui · Vue 3</span></div>'''
    elif visual == "security":
        visual_html = '''<div class="security-row"><code>HMAC-SHA256</code><span>CORS</span></div>'''
    elif visual == "pipeline":
        steps = "".join(
            f'<span class="pipeline-step">{step}</span>' + (f'<span class="pipeline-arrow" aria-hidden="true">→</span>' if i < 4 else "")
            for i, step in enumerate(PIPELINE[lang])
        )
        visual_html = f'<div class="pipeline">{steps}</div>'
    pet = ""
    if card.get("pet"):
        pet_class = "card-pet" if card["span"] == "card-wide" else "share-pet"
        pet = f'<img class="{pet_class}" src="{asset(current, "img/pet/" + card["pet"])}" width="{64 if pet_class == "card-pet" else 150}" height="{64 if pet_class == "card-pet" else 150}" alt="">'
    return f'''<article class="bento-card {card['span']} reveal">
      <span class="bento-icon{' bento-icon--light' if card['span'] == 'card-share' else ''}" aria-hidden="true">{icon(HEADER_ICONS.get(card['icon'], 'i-spark'))}</span>
      <h3>{title}</h3><p>{desc}</p>{visual_html}{pet}
    </article>'''


def doc_card(lang: str, current: str, slug: str, large: bool = False) -> str:
    d = DOCS[slug]
    href = docs_url(current, lang, slug)
    items = "".join(f"<li>{item}</li>" for item in d["sections"][lang])
    return f'''<article class="docs-home-card{' docs-home-card--large' if large else ''} reveal">
      <div class="docs-home-top"><span class="lang-badge">{d['label']}</span><span class="version-pill">{d['version']}</span></div>
      <h3>{d['title'][lang]}</h3>
      <p>{d['summary'][lang]}</p>
      <ul>{items}</ul>
      <a class="text-link" href="{href}">{UI[lang]['read_guide']} {icon('i-arrow', 'icon-xs')}</a>
    </article>'''


def home_body(lang: str, current: str) -> str:
    t = UI[lang]
    root = root_prefix(current)
    hero_chips = {
        "php": "PHP · attributes",
        "go": "Go · structs",
        "rust": "Rust · macros",
        "ui": "Shared UI",
    }
    tracks = ""
    for slug in ("php", "go", "rust"):
        d = DOCS[slug]
        facts = "".join(f"<li>{f}</li>" for f in d["facts"][lang])
        tracks += f'''<article class="track-card track-{slug} reveal">
          <div class="track-top"><span class="lang-badge">{d['label']}</span><span class="version-pill">{d['version']}</span></div>
          <img class="track-pet" src="{asset(current, "img/pet/" + d['pet'])}" width="64" height="64" alt="" aria-hidden="true">
          <h3>{d['label']}</h3>
          <p class="track-tagline">{d['tagline'][lang]}</p>
          <p>{d['summary'][lang]}</p>
          <ul class="track-facts">{facts}</ul>
          {command_box(f"cmd-{slug}", d['install'], lang)}
          <div class="track-links"><a href="{docs_url(current, lang, slug)}">{t['read_guide']} {icon('i-arrow', 'icon-xs')}</a><a href="{d['repo']}" target="_blank" rel="noopener">{t['github']} {icon('i-external', 'icon-xs')}</a></div>
        </article>'''
    ui = DOCS["ui"]
    ui_band = f'''<article class="ui-band reveal">
      <div class="ui-band-copy">
        <div class="track-top"><span class="lang-badge">UI</span><span class="version-pill">{ui['version']}</span></div>
        <h3>{ui['title'][lang]}</h3>
        <p>{ui['summary'][lang]}</p>
        <p class="ui-note">{ui['tagline'][lang]} · {ui['frameworks']}</p>
        {command_box("cmd-ui", ui['install'], lang)}
        <div class="track-links"><a href="{docs_url(current, lang, 'ui')}">{t['read_guide']} {icon('i-arrow', 'icon-xs')}</a><a href="{ui['repo']}" target="_blank" rel="noopener">{t['github']} {icon('i-external', 'icon-xs')}</a></div>
      </div>
      <img class="ui-shot" src="{asset(current, 'img/ui/social-preview.svg')}" width="1280" height="640" loading="lazy" decoding="async" alt="">
    </article>'''

    compare_codes = {
        "php": (r'''use erikwang2013\apidoc\annotation as Apidoc;

#[Apidoc\Title("Get user")]
#[Apidoc\Method("GET")]
#[Apidoc\Url("/users/{id}")]
#[Apidoc\RouteParam(
    name: "id", type: "int"
)]
#[Apidoc\Returned(
    name: "name", type: "string"
)]
public function show(int $id) { }''', "php", "User.php", "cmp-php"),
        "go": ('''s.Register(apidoc.Route{
    Method: "GET",
    URL:    "/users/:id",
    Handler: getUser,
    Doc: apidoc.Doc{
        Title: "Get user",
        Params: []apidoc.Param{
            {Name: "id", In: "path",
             Type: "int", Required: true},
        },
        Responses: []apidoc.Response{
            {Name: "name", Type: "string"},
        },
    },
})''', "go", "main.go", "cmp-go"),
        "rust": ('''#[apidoc::title("Get user")]
#[apidoc::method("GET")]
#[apidoc::url("/users/{id}")]
#[apidoc::route_param(
    name = "id", ty = "int", required
)]
#[apidoc::returned(
    name = "name", ty = "string"
)]
async fn get_user() {}''', "rust", "user.rs", "cmp-rust"),
    }
    compare = ""
    for slug in ("php", "go", "rust"):
        d = DOCS[slug]
        code, lex, filename, cid = compare_codes[slug]
        compare += f'''<article class="compare-card reveal">
          <div class="compare-head"><span class="lang-badge">{d['label']}</span><a href="{docs_url(current, lang, slug)}">{t['read_guide']} {icon('i-arrow', 'icon-xs')}</a></div>
          {code_window(code, lex, filename, cid, lang)}
        </article>'''

    features = "".join(feature_card(lang, current, i, c) for i, c in enumerate(FEATURE_CARDS))
    iteration = "".join(f'<div class="iteration-item"><strong>{a}</strong><p>{b}</p></div>' for a, b in ITERATION[lang])
    adapters = "".join(
        f'''<article class="adapter-group reveal"><div class="adapter-head"><h3>{g['label']}</h3><span>{g['count']}</span></div><div class="adapter-chips">{''.join(f'<span>{x}</span>' for x in g['items'])}</div></article>'''
        for g in ADAPTER_GROUPS
    )
    install_cards = ""
    for slug in SLUGS:
        d = DOCS[slug]
        install_cards += f'''<article class="install-card reveal">
          <div class="track-top"><span class="lang-badge">{d['label']}</span><span class="version-pill">{d['version']}</span></div>
          <h3>{d['title'][lang]}</h3>
          {command_box(f"install-{slug}", d['install'], lang)}
          <a class="text-link" href="{docs_url(current, lang, slug)}">{t['read_guide']} {icon('i-arrow', 'icon-xs')}</a>
        </article>'''
    versions = ""
    for v in VERSIONS:
        d = DOCS[v["key"]]
        points = "".join(f"<li>{p}</li>" for p in v["points"][lang])
        versions += f'''<article class="version-card reveal">
          <div class="track-top"><span class="lang-badge">{d['label']}</span><strong>{v['version']}</strong></div>
          <h3>{v['title'][lang]}</h3>
          <ul>{points}</ul>
          <a class="text-link" href="{d['release_url']}" target="_blank" rel="noopener">{t['release_notes']} {icon('i-external', 'icon-xs')}</a>
        </article>'''
    pets = "".join(
        f'''<figure class="pet-card reveal"><img src="{asset(current, "img/pet/" + f)}" width="260" height="260" loading="lazy" decoding="async" alt="Apidoc pet: {en_name}"><figcaption><strong>{name if lang == 'zh' else en_name}</strong><code>{code}</code></figcaption></figure>'''
        for f, name, en_name, code in PETS
    )
    download_links = [
        ("Packagist", "PHP package", "https://packagist.org/packages/erikwang2013/apidoc-php"),
        ("apidoc-php", "GitHub", DOCS["php"]["repo"]),
        ("apidoc-go", "v1.1.3", DOCS["go"]["repo"]),
        ("apidoc-rust", "v2.2.2", DOCS["rust"]["repo"]),
        ("apidoc-ui", "v3.4.4", DOCS["ui"]["repo"]),
    ]
    download_links_html = "".join(
        f'<a href="{url}" target="_blank" rel="noopener">{label}<span>{meta}</span></a>' for label, meta, url in download_links
    )

    body = f'''<section class="hero" aria-labelledby="hero-title">
  <div class="hero-bg" aria-hidden="true"><canvas id="hero-canvas"></canvas></div>
  <div class="wrap hero-grid">
    <div class="hero-copy">
      <p class="hero-kicker">{icon('i-spark', 'icon-xs')} {t['hero_kicker']}</p>
      <h1 id="hero-title">{t['hero_title']}</h1>
      <p class="hero-sub">{t['hero_sub']}</p>
      <div class="hero-actions">
        <a class="btn btn-primary" href="#languages">{t['choose_language']} {icon('i-arrow')}</a>
        <a class="btn btn-secondary" href="{docs_hub_url(current, lang)}">{t['read_guides']}</a>
      </div>
    </div>
    <div class="hero-visual" aria-hidden="true">
      <div class="orbit orbit-1"></div><div class="orbit orbit-2"></div>
      <img class="hero-pet" src="{asset(current, 'img/apidoc-pet.svg')}" width="300" height="300" alt="">
      <div class="float-chip chip-php">PHP · attributes</div>
      <div class="float-chip chip-go">Go · structs</div>
      <div class="float-chip chip-rust">Rust · macros</div>
      <div class="float-chip chip-ui">Shared UI</div>
    </div>
  </div>
</section>

<section class="stats-band" aria-label="Apidoc">
  <div class="wrap"><div class="stats-grid reveal">
    <div class="stat"><strong>3</strong><span>{t['stats_languages']}</span></div>
    <div class="stat"><strong>16</strong><span>{t['stats_adapters']}</span></div>
    <div class="stat"><strong>1</strong><span>{t['stats_ui']}</span></div>
    <div class="stat"><strong>12</strong><span>{t['stats_pets']}</span></div>
  </div></div>
</section>

<section class="section section-about" id="about" aria-labelledby="about-title">
  <div class="wrap about-grid">
    <div class="about-copy reveal">
      <h2 id="about-title">{t['intro_title']}</h2>
      <p>{t['intro_p1']}</p>
      <p>{t['intro_p2']}</p>
      <p class="about-source">{t['intro_source']}</p>
      <div class="about-tags"><span>PHP 8.0+ · CI 8.3/8.5/8.6</span><span>Go &gt;= 1.24</span><span>Rust &gt;= 1.82</span><span>MIT</span></div>
    </div>
    <figure class="about-figure reveal">
      <img src="{asset(current, 'img/php/social-preview-en.svg' if lang == 'en' else 'img/social-preview.svg')}" width="1280" height="640" loading="lazy" decoding="async" alt="{DOCS['php']['image_alt'][lang]}">
      <figcaption>{t['intro_caption']}</figcaption>
    </figure>
  </div>
</section>

<section class="section section-languages" id="languages" aria-labelledby="languages-title">
  <div class="wrap">
    <div class="section-head reveal"><h2 id="languages-title">{t['languages_title']}</h2><p>{t['languages_sub']}</p></div>
    <div class="track-grid">{tracks}</div>
    {ui_band}
  </div>
</section>

<section class="section section-compare" id="compare" aria-labelledby="compare-title">
  <div class="wrap">
    <div class="section-head reveal"><h2 id="compare-title">{t['compare_title']}</h2><p>{t['compare_sub']}</p></div>
    <div class="compare-grid">{compare}</div>
  </div>
</section>

<section class="section section-features" id="features" aria-labelledby="features-title">
  <div class="wrap">
    <div class="section-head reveal"><h2 id="features-title">{t['features_title']}</h2><p>{t['features_sub']}</p></div>
    <div class="bento">{features}</div>
    <div class="iteration reveal">{iteration}</div>
  </div>
</section>

<section class="section section-docs-home" id="docs" aria-labelledby="docs-title">
  <div class="wrap">
    <div class="section-head reveal"><h2 id="docs-title">{t['docs_title']}</h2><p>{t['docs_sub']}</p></div>
    <div class="docs-home-grid">{"".join(doc_card(lang, current, s) for s in SLUGS)}</div>
    <div class="docs-home-cta reveal"><a class="btn btn-primary" href="{docs_hub_url(current, lang)}">{t['open_docs']} {icon('i-arrow')}</a></div>
  </div>
</section>

<section class="section section-adapters" id="adapters" aria-labelledby="adapters-title">
  <div class="wrap">
    <div class="section-head reveal"><h2 id="adapters-title">{t['adapters_title']}</h2><p>{t['adapters_sub']}</p></div>
    <div class="adapter-groups">{adapters}</div>
  </div>
</section>

<section class="section section-install" id="install" aria-labelledby="install-title">
  <div class="wrap">
    <div class="section-head reveal"><h2 id="install-title">{t['install_title']}</h2><p>{t['install_sub']}</p></div>
    <div class="install-cards">{install_cards}</div>
    <p class="install-note">{t['install_note']}</p>
  </div>
</section>

<section class="section section-versions" id="versions" aria-labelledby="versions-title">
  <div class="wrap">
    <div class="section-head reveal"><h2 id="versions-title">{t['versions_title']}</h2><p>{t['versions_sub']}</p></div>
    <div class="version-grid">{versions}</div>
  </div>
</section>

<section class="section section-pets" id="pets" aria-labelledby="pets-title">
  <div class="wrap">
    <div class="section-head reveal"><h2 id="pets-title">{t['pets_title']}</h2><p>{t['pets_sub']}</p></div>
    <div class="pet-grid">{pets}</div>
    <p class="pet-license">{t['pets_license']} <a href="https://github.com/erikwang2013/apidoc-php/blob/main/ASSETS-LICENSE.md" target="_blank" rel="noopener">ASSETS-LICENSE.md</a>.</p>
  </div>
</section>

<section class="section section-download" id="download" aria-labelledby="download-title">
  <div class="wrap">
    <div class="download-panel reveal">
      <div class="download-copy">
        <h2 id="download-title">{t['download_title']}</h2>
        <p>{t['download_sub']}</p>
        <div class="download-actions">
          <a class="btn btn-light" href="{docs_hub_url(current, lang)}">{t['download_docs']} {icon('i-arrow')}</a>
          <a class="btn btn-outline-light" href="https://github.com/erikwang2013" target="_blank" rel="noopener">{t['download_github']} {icon('i-external')}</a>
        </div>
      </div>
      <img class="download-pet" src="{asset(current, 'img/pet/knocking.svg')}" width="66" height="66" alt="" aria-hidden="true">
      <div class="download-links">{download_links_html}</div>
    </div>
  </div>
</section>'''
    return body


def home_jsonld(lang: str, current: str) -> str:
    data = {
        "@context": "https://schema.org",
        "@graph": [
            person_node(),
            organization_node(),
            website_node(),
            {
                "@type": "SoftwareApplication",
                "@id": SITE_URL + "/#software",
                "name": "Apidoc",
                "description": UI[lang]["hero_sub"],
                "applicationCategory": "DeveloperApplication",
                "operatingSystem": "Any",
                "programmingLanguage": ["PHP", "Go", "Rust"],
                "license": "https://opensource.org/licenses/MIT",
                "author": {"@id": SITE_URL + "/#person"},
                "publisher": {"@id": SITE_URL + "/#organization"},
                "url": canonical_url(current),
                "inLanguage": HTML_LANG[lang],
                "image": SITE_URL + "/assets/img/social-preview.png",
                "screenshot": SITE_URL + "/assets/img/social-preview.png",
                "sameAs": ["https://github.com/erikwang2013"],
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            },
        ],
    }
    return jsonld_script(data)


def docs_hub_jsonld(lang: str, current: str) -> str:
    t = UI[lang]
    canonical = canonical_url(current)
    data = {
        "@context": "https://schema.org",
        "@graph": [
            person_node(),
            organization_node(),
            website_node(),
            {
                "@type": "CollectionPage",
                "@id": canonical,
                "url": canonical,
                "name": t["docs_hub_title"],
                "description": t["docs_hub_sub"],
                "inLanguage": HTML_LANG[lang],
                "isPartOf": {"@id": SITE_URL + "/#website"},
                "breadcrumb": {"@id": canonical + "#breadcrumb"},
                "mainEntity": {
                    "@type": "ItemList",
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": index + 1,
                            "name": DOCS[slug]["title"][lang],
                            "url": canonical_url(f"{DOCS_PREFIX[lang]}{slug}.html"),
                        }
                        for index, slug in enumerate(SLUGS)
                    ],
                },
            },
            {
                "@type": "FAQPage",
                "@id": canonical + "#faq",
                "url": canonical + "#faq",
                "inLanguage": HTML_LANG[lang],
                "isPartOf": {"@id": SITE_URL + "/#website"},
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": question,
                        "acceptedAnswer": {"@type": "Answer", "text": answer},
                    }
                    for question, answer in FAQ[lang]
                ],
            },
            breadcrumb_node(
                current,
                [
                    (t["home"], canonical_url(HOME_REL[lang])),
                    (t["docs"], canonical),
                ],
            ),
        ],
    }
    return jsonld_script(data)


def doc_jsonld(lang: str, current: str, slug: str) -> str:
    d = DOCS[slug]
    t = UI[lang]
    canonical = canonical_url(current)
    data = {
        "@context": "https://schema.org",
        "@graph": [
            person_node(),
            organization_node(),
            website_node(),
            {
                "@type": "TechArticle",
                "@id": canonical + "#article",
                "headline": d["h1"][lang],
                "description": d["summary"][lang],
                "url": canonical,
                "mainEntityOfPage": {"@id": canonical},
                "inLanguage": HTML_LANG[lang],
                "author": {"@id": SITE_URL + "/#person"},
                "publisher": {"@id": SITE_URL + "/#organization"},
                "isPartOf": {"@id": canonical_url(DOCS_HUB_REL[lang])},
                "about": d["label"],
                "articleSection": d["label"],
                "dateModified": page_lastmod(current),
                "image": SITE_URL + "/assets/img/social-preview.png",
                "keywords": d["seo_keywords"][lang],
            },
            breadcrumb_node(
                current,
                [
                    (t["home"], canonical_url(HOME_REL[lang])),
                    (t["docs"], canonical_url(DOCS_HUB_REL[lang])),
                    (d["label"], canonical),
                ],
            ),
        ],
    }
    return jsonld_script(data)


def build_home(lang: str) -> None:
    current = "index.html" if lang == "zh" else "en/index.html"
    title = "Apidoc · PHP、Go、Rust 通用 API 文档体系" if lang == "zh" else "Apidoc · API documentation for PHP, Go and Rust"
    description = (
        "Apidoc 是 PHP、Go、Rust 通用的 API 文档体系：注解生成、在线调试、任意协议调试、Mock、多应用版本、鉴权、导出与共享文档 UI。"
        if lang == "zh" else
        "Apidoc is an API documentation system for PHP, Go and Rust: annotations, live debugging, Mock, apps/versions, auth, exports and a shared docs UI."
    )
    body = home_body(lang, current)
    write(current, page_shell(lang, current, body, title, description, extra_head=home_jsonld(lang, current)))


# ---------------------------------------------------------------------------
# Docs hub
# ---------------------------------------------------------------------------

def render_docs_hub(lang: str) -> None:
    current = "docs/index.html" if lang == "zh" else "en/docs/index.html"
    t = UI[lang]
    cards = "".join(doc_card(lang, current, s, large=True) for s in SLUGS)
    steps = "".join(
        f'<div class="workflow-step"><span class="workflow-index">{i + 1}</span><strong>{step}</strong></div>'
        for i, step in enumerate(t["workflow_steps"])
    )
    rows = "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in t["compare_rows"]
    )
    table = f'''<div class="table-scroll"><table class="compare-table"><thead><tr>{''.join(f'<th scope="col">{h}</th>' for h in t['compare_headers'])}</tr></thead><tbody>{rows}</tbody></table></div>'''
    faq_items = "".join(
        f'<details class="faq-item"><summary>{html.escape(question)}<span class="faq-icon" aria-hidden="true"></span></summary><p>{html.escape(answer)}</p></details>'
        for question, answer in FAQ[lang]
    )
    faq = f'''<section class="section faq-section" aria-labelledby="faq-title">
    <div class="section-head"><h2 id="faq-title">{t['faq_title']}</h2><p>{t['faq_sub']}</p></div>
    <div class="faq-list">{faq_items}</div>
  </section>'''
    body = f'''<section class="docs-hero">
  <div class="wrap">
    <p class="docs-breadcrumb"><a href="{home_url(current, lang)}">{t['home']}</a><span>/</span>{t['docs']}</p>
    <h1>{t['docs_hub_title']}</h1>
    <p>{t['docs_hub_sub']}</p>
    <p class="docs-meta">{t['docs_hub_meta']}</p>
  </div>
</section>
<div class="wrap docs-hub-body">
  <div class="docs-home-grid docs-hub-grid">{cards}</div>
  <section class="section workflow-section" aria-labelledby="workflow-title">
    <div class="section-head"><h2 id="workflow-title">{t['workflow_title']}</h2><p>{t['workflow_sub']}</p></div>
    <div class="workflow">{steps}</div>
  </section>
  <section class="section compare-section" aria-labelledby="compare-table-title">
    <div class="section-head"><h2 id="compare-table-title">{t['compare_table_title']}</h2><p>{t['compare_table_sub']}</p></div>
    {table}
  </section>
  {faq}
  <div class="docs-hub-cta"><a class="btn btn-primary" href="{home_url(current, lang)}#languages">{t['choose_language']} {icon('i-arrow')}</a><a class="btn btn-secondary" href="{home_url(current, lang)}">{t['home']}</a></div>
</div>'''
    title = t["docs_hub_seo_title"]
    description = t["docs_hub_meta_description"]
    write(current, page_shell(lang, current, body, title, description, extra_head=docs_hub_jsonld(lang, current), og_type="website"))


# ---------------------------------------------------------------------------
# Markdown docs
# ---------------------------------------------------------------------------

def add_heading_ids(body: str) -> tuple[str, list[tuple[int, str, str]]]:
    headings: list[tuple[int, str, str]] = []

    def repl(match: re.Match[str]) -> str:
        level = int(match.group(1))
        inner = match.group(2)
        idx = len(headings) + 1
        hid = f"sec-{idx}"
        text = re.sub(r"<[^>]+>", "", inner)
        headings.append((level, hid, text))
        return f'<h{level} id="{hid}">{inner}</h{level}>'

    body = re.sub(r"<h([23])>(.*?)</h\1>", repl, body, flags=re.S)
    return body, headings


def image_dimensions(current: str, src: str) -> tuple[int, int] | None:
    """Intrinsic dimensions for local SVG/PNG images, if they can be read."""
    if src.startswith(("http://", "https://", "//", "data:")):
        return None
    path = (ROOT / posixpath.dirname(current) / src).resolve()
    try:
        path.relative_to(ROOT.resolve())
    except ValueError:
        return None
    if not path.is_file():
        return None
    suffix = path.suffix.lower()
    if suffix == ".svg":
        head = path.read_text(encoding="utf-8", errors="ignore")[:2000]
        # 只看根 <svg> 标签: 内部 pattern 也带 width/height, 不能误当图片尺寸
        svg_tag = head[: head.find(">") + 1] if ">" in head else head
        width = re.search(r'\bwidth="([\d.]+)"', svg_tag)
        height = re.search(r'\bheight="([\d.]+)"', svg_tag)
        if width and height:
            return int(float(width.group(1))), int(float(height.group(1)))
        view_box = re.search(r'\bviewBox="([^"]+)"', svg_tag)
        if view_box:
            parts = re.split(r"[\s,]+", view_box.group(1).strip())
            if len(parts) == 4:
                return int(float(parts[2])), int(float(parts[3]))
    elif suffix == ".png":
        data = path.read_bytes()[:24]
        if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
            return (
                int.from_bytes(data[16:20], "big"),
                int.from_bytes(data[20:24], "big"),
            )
    return None


def render_markdown(markdown_text: str, lang: str, current: str) -> tuple[str, str]:
    root = root_prefix(current)
    docsbase = DOCS_PREFIX[lang]
    markdown_text = (
        markdown_text.replace("{{root}}", root)
        .replace("{{docsbase}}", docsbase)
        .replace("{{imglang}}", IMAGE_LANG[lang])
    )
    code_blocks: list[str] = []

    def stash(match: re.Match[str]) -> str:
        language = (match.group(1).strip().split()[0] if match.group(1).strip() else "text").lower()
        code = match.group(2)
        try:
            options = {"stripall": True}
            if language == "php":
                options["startinline"] = True
            lexer = get_lexer_by_name(language, **options)
        except ClassNotFound:
            lexer = TextLexer(stripall=True)
        rendered = highlight(code, lexer, HtmlFormatter(nowrap=True))
        slot = len(code_blocks)
        code_blocks.append(f'<pre class="highlight"><code class="language-{html.escape(language)}">{rendered}</code></pre>')
        return f'\n\n<div data-code-slot="{slot}"></div>\n\n'

    source = re.sub(r"^[ \t]*```([^\n`]*)\n(.*?)^[ \t]*```[ \t]*$", stash, markdown_text, flags=re.S | re.M)
    body = markdown.Markdown(extensions=["tables"]).convert(source)
    for i, block in enumerate(code_blocks):
        body = body.replace(f'<div data-code-slot="{i}"></div>', block)
    body = body.replace("<table>", '<div class="table-scroll"><table>').replace("</table>", "</table></div>")
    body = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', body)
    image_index = 0

    def render_image(match: re.Match[str]) -> str:
        nonlocal image_index
        attrs = match.group(1).strip()
        # Markdown 图片会输出自闭合 "/", 不能让它跑到新增属性前面
        if attrs.endswith("/"):
            attrs = attrs[:-1].rstrip()
        if "width=" not in attrs or "height=" not in attrs:
            src_match = re.search(r'\bsrc="([^"]+)"', attrs)
            if src_match:
                dimensions = image_dimensions(current, src_match.group(1))
                if dimensions:
                    attrs += f' width="{dimensions[0]}" height="{dimensions[1]}"'
        if "loading=" not in attrs:
            attrs = ('loading="eager" ' if image_index == 0 else 'loading="lazy" ') + attrs
        if image_index == 0 and "fetchpriority=" not in attrs:
            attrs = 'fetchpriority="high" ' + attrs
        if "decoding=" not in attrs:
            attrs += ' decoding="async"'
        image_index += 1
        return "<img " + attrs + ">"

    body = re.sub(r'<img ([^>]*?)>', render_image, body)
    body, headings = add_heading_ids(body)
    toc = ['<ul class="docs-toc">']
    for level, hid, text in headings:
        cls = ' class="is-sub"' if level == 3 else ""
        toc.append(f'<li{cls}><a href="#{hid}">{html.escape(text)}</a></li>')
    toc.append("</ul>")
    return body, "".join(toc)


def render_doc(lang: str, slug: str) -> None:
    current = f"{DOCS_PREFIX[lang]}{slug}.html"
    d = DOCS[slug]
    t = UI[lang]
    source_file = HERE / "content" / lang / f"{slug}.md"
    body_md = source_file.read_text(encoding="utf-8")
    article, toc = render_markdown(body_md, lang, current)
    other_links = "".join(
        f'<a class="docs-next-link" href="{docs_url(current, lang, s)}"><span class="lang-badge">{DOCS[s]["label"]}</span><strong>{DOCS[s]["title"][lang]}</strong>{icon('i-arrow', 'icon-xs')}</a>'
        for s in SLUGS if s != slug
    )
    hero = f'''<section class="docs-hero">
  <div class="wrap">
    <p class="docs-breadcrumb"><a href="{home_url(current, lang)}">{t['home']}</a><span>/</span><a href="{docs_hub_url(current, lang)}">{t['docs']}</a><span>/</span>{d['label']}</p>
    <div class="docs-badges"><span class="lang-badge">{d['label']}</span><span class="version-pill">{d['version']}</span></div>
    <h1>{d['h1'][lang]}</h1>
    <p>{d['summary'][lang]}</p>
    <div class="docs-actions"><a class="text-link" href="{d['repo']}" target="_blank" rel="noopener">{t['github']} {icon('i-external', 'icon-xs')}</a><a class="text-link" href="{d['source_url']}" target="_blank" rel="noopener">{t['docs_source']} {icon('i-external', 'icon-xs')}</a></div>
    <p class="docs-meta">{t['docs_version']} {d['version']} / {d['source_label'][lang]}</p>
  </div>
</section>'''
    end = f'''<div class="docs-end">
  <div><p><strong>{t['docs_install']}</strong></p>{command_box("doc-install-" + slug, d['install'], lang)}</div>
  <a class="btn btn-secondary" href="{docs_hub_url(current, lang)}">{t['docs_back']}</a>
</div>
<div class="docs-next"><h2>{t['docs_next_title']}</h2><div class="docs-next-grid">{other_links}</div></div>
<div class="docs-end docs-help">
  <div><p><strong>{t['docs_help']}</strong></p><p>{t['docs_help_text']}</p></div>
  <a class="btn btn-secondary" href="{d['repo']}/issues" target="_blank" rel="noopener">{t['docs_issue']} {icon('i-external')}</a>
</div>'''
    layout = f'''<div class="wrap docs-layout">
  <aside class="docs-sidebar">
    <p class="docs-sidebar-title">{t['docs_toc']}</p>
    {toc}
    <a class="docs-edit" href="{d['source_url']}" target="_blank" rel="noopener">{t['docs_source']} {icon('i-external', 'icon-xs')}</a>
  </aside>
  <article class="docs-article">
    <details class="docs-toc-mobile"><summary>{t['docs_toc']}</summary>{toc}</details>
    {article}
    {end}
  </article>
</div>'''
    title = d["seo_title"][lang]
    description = d["meta_description"][lang]
    article_meta = (
        f'<meta property="article:modified_time" content="{page_lastmod(current)}">'
        f'<meta property="article:section" content="{html.escape(d["label"], quote=True)}">'
    )
    write(current, page_shell(lang, current, hero + layout, title, description, extra_head=doc_jsonld(lang, current, slug) + article_meta, og_type="article"))


# ---------------------------------------------------------------------------
# Helpers and entry
# ---------------------------------------------------------------------------

def write(rel_path: str, content: str) -> None:
    path = ROOT / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"wrote {rel_path} ({len(content.encode('utf-8')):,} bytes)")


def build_redirect() -> None:
    write(
        "docs.html",
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta http-equiv="refresh" content="0;url=docs/index.html">'
        '<meta name="robots" content="noindex,follow">'
        f'<link rel="canonical" href="{SITE_URL}/docs/">'
        '<title>Apidoc Docs</title></head>'
        '<body><p><a href="docs/index.html">Apidoc 使用文档</a></p></body></html>',
    )


def build_404() -> None:
    write(
        "404.html",
        f'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>页面未找到 · Apidoc</title>
  <meta name="robots" content="noindex,follow">
  <meta name="theme-color" content="#f7f6fc">
  <link rel="icon" href="assets/img/apidoc-pet.svg" type="image/svg+xml">
  <link rel="stylesheet" href="assets/css/style.css?v={ASSET_VERSION}">
</head>
<body>
  <main class="wrap not-found">
    <img src="assets/img/pet/terrified.svg" width="120" height="120" alt="" aria-hidden="true">
    <p class="not-found-code">404</p>
    <h1>页面未找到 / Page not found</h1>
    <p>这个地址不存在，可能是链接过期或拼写错误。<br>This page does not exist. The link may be outdated or mistyped.</p>
    <div class="not-found-actions">
      <a class="btn btn-primary" href="index.html">返回首页 / Home</a>
      <a class="btn btn-secondary" href="docs/index.html">使用文档 / Guides</a>
    </div>
  </main>
</body>
</html>
''',
    )


def build_robots() -> None:
    write(
        "robots.txt",
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n",
    )


def build_sitemap() -> None:
    home_paths = set(HOME_REL.values())
    hub_paths = set(DOCS_HUB_REL.values())
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">',
    ]
    for rel_path in site_pages():
        if rel_path in home_paths:
            changefreq, priority = "weekly", "1.0"
        elif rel_path in hub_paths:
            changefreq, priority = "monthly", "0.8"
        else:
            changefreq, priority = "monthly", "0.7"
        lines.append("  <url>")
        lines.append(f"    <loc>{xml_escape(canonical_url(rel_path))}</loc>")
        lines.append(f"    <lastmod>{page_lastmod(rel_path)}</lastmod>")
        lines.append(f"    <changefreq>{changefreq}</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        for hreflang, href in lang_alternates(rel_path):
            lines.append(
                '    <xhtml:link rel="alternate" '
                f'hreflang="{hreflang}" href="{xml_escape(href)}"/>'
            )
        image = page_image(rel_path)
        if image:
            image_path, image_title = image
            lines.append("    <image:image>")
            lines.append(
                "      <image:loc>"
                f"{xml_escape(SITE_URL + '/' + image_path)}</image:loc>"
            )
            lines.append(
                f"      <image:title>{xml_escape(image_title)}</image:title>"
            )
            lines.append("    </image:image>")
        lines.append("  </url>")
    lines.append("</urlset>")
    write("sitemap.xml", "\n".join(lines) + "\n")


def main() -> None:
    for lang in LANGS:
        build_home(lang)
        render_docs_hub(lang)
        for slug in SLUGS:
            render_doc(lang, slug)
    build_search_index()
    build_redirect()
    build_404()
    build_robots()
    build_sitemap()


if __name__ == "__main__":
    main()
