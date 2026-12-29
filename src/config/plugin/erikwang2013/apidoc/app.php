<?php
return [
    'enable'  => true,
    'apidoc' => [
        // （选配）文档标题，显示在左上角与首页
        'title'              => 'Apidoc',
        // （选配）文档描述，显示在首页
        'desc'               => '',
        // （必须）设置文档的应用/版本
        'apps'           => [
            [
                // （必须）标题
                'title'=>'Api接口',
                // （必须）控制器目录地址
                'path'=>'app\controller',
                // （必须）唯一的key
                'key'=>'erik.xyz',
            ]
        ],
        // （必须）指定通用注释定义的文件地址
        'definitions'        => "app\common\controller\Definitions",
        // （必须）自动生成url规则，当接口不添加@Apidoc\Url ("xxx")注解时，使用以下规则自动生成
        'auto_url' => [
            // 字母规则，lcfirst=首字母小写；ucfirst=首字母大写；
            'letter_rule' => "lcfirst",
            // url前缀
            'prefix'=>"",
        ],
        // （选配）是否自动注册路由
        'auto_register_routes'=>false,
        // （必须）缓存配置
        'cache'              => [
            // 是否开启缓存
            'enable' => false,
        ],
        // （必须）权限认证配置
        'auth'               => [
            // 是否启用密码验证(开启后分享/缓存/生成器等管理接口才可用)
            'enable'     => false,
            // 全局访问密码(启用认证前必须改掉示例默认值)
            'password'   => "123456",
            // token HMAC 签名密钥(启用认证前必须改成随机值)
            'secret_key' => "apidoc#erik.xyz",
            // 授权访问后的有效期
            'expire' => 24*60*60,
            // 同一 IP 每分钟登录尝试上限,0 表示关闭
            'login_rate_limit' => 20,
            // 明文密码登录必须走 HTTPS(本机回环地址除外)
            'require_https' => true,
            // 反向代理终止 TLS 时,信任 X-Forwarded-Proto 判断 HTTPS
            'trust_proxy' => false
        ],
        // 全局参数
        'params'=>[
            // （选配）全局的请求Header
            'header'=>[
                // name=字段名，type=字段类型，require=是否必须，default=默认值，desc=字段描述
                ['name'=>'Authorization','type'=>'string','require'=>true,'desc'=>'身份令牌Token'],
            ],
            // （选配）全局的请求Query
            'query'=>[
                // 同上 header
            ],
            // （选配）全局的请求Body
            'body'=>[
                // 同上 header
            ],
        ],
        // 全局响应体
        'responses'=>[
            // 成功响应体
            'success'=>[
                ['name'=>'code','desc'=>'业务代码','type'=>'int','require'=>1],
                ['name'=>'message','desc'=>'业务信息','type'=>'string','require'=>1],
                //参数同上 headers；main=true来指定接口Returned参数挂载节点
                ['name'=>'data','desc'=>'业务数据','main'=>true,'type'=>'object','require'=>1],
            ],
            // 异常响应体
            'error'=>[
                ['name'=>'code','desc'=>'业务代码','type'=>'int','require'=>1,'md'=>'/docs/HttpError.md'],
                ['name'=>'message','desc'=>'业务信息','type'=>'string','require'=>1],
            ]
        ],
        // （选配）全局响应状态码
        'responses_status'=>[
            [
                'name'=>'200',
                'desc'=>'请求成功'
            ],
            [
                'name'=>'401',
                'desc'=>'登录令牌无效',
                'contentType'=>''
            ],
        ],
        //（选配）默认作者
        'default_author'=>'',
        //（选配）默认请求类型
        'default_method'=>'GET',
        //（选配）Apidoc允许跨域访问
        'allowCrossDomain'=>false,
        //（选配）跨域 Origin 白名单（数组）。留空/不配置=保持原行为：回显请求的 Origin；
        // 配置后仅当请求 Origin 命中白名单才下发 CORS 头，未命中则不下发任何 CORS 头
        // 例：['https://admin.example.com', 'https://doc.example.com']
        'cors_origins'=>[],

        // （选配）解析时忽略的方法
        'ignored_methods'=>[],

        // （选配）数据库配置
        'database'=>[],
        // （选配）Markdown文档
        'docs'              => [],
        // （选配）接口生成器配置 注意：是一个二维数组
        'generator' =>[]
    ]
];
