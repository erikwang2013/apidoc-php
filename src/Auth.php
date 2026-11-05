<?php
declare(strict_types = 1);

namespace erikwang2013\apidoc;

use erikwang2013\apidoc\exception\ErrorException;
use erikwang2013\apidoc\utils\Cache;
use erikwang2013\apidoc\utils\Helper;

class Auth
{
    /**
     * 示例配置里的默认凭据,等同公开密码/公开签名密钥
     */
    const DEFAULT_PASSWORD = '123456';
    const DEFAULT_SECRET = 'apidoc#erik.xyz';

    protected $authConfig = [];

    public function __construct($config)
    {
        $authConfig = !empty($config['auth'])?$config['auth']:[];
        if (empty($authConfig['secret_key'])){
            $authConfig['secret_key'] = "";
        }
        if (!empty($authConfig['enable']) && empty($authConfig['secret_key'])){
            throw new ErrorException("apidoc auth 配置缺少 secret_key,请配置 auth.secret_key");
        }
        if (!empty($authConfig['enable']) && empty($authConfig['password'])){
            // 启用密码验证却没有配置密码,直接报错,避免后续 md5(null) 出错
            throw new ErrorException("auth password not configured");
        }
        if (empty($authConfig['expire'])){
            $authConfig['expire'] = 86400;
        }
        if (!isset($authConfig['login_rate_limit'])) {
            $authConfig['login_rate_limit'] = 20;
        }
        if (!isset($authConfig['require_https'])) {
            $authConfig['require_https'] = true;
        }
        if (!isset($authConfig['trust_proxy'])) {
            $authConfig['trust_proxy'] = false;
        }
        if (!empty($authConfig['enable'])) {
            // 默认值在仓库里公开,启用认证时必须改掉,否则密码与 token 都可被伪造
            if ((string)$authConfig['password'] === self::DEFAULT_PASSWORD) {
                throw new ErrorException("auth.password 仍为示例默认值,请修改后再启用认证");
            }
            if ((string)$authConfig['secret_key'] === self::DEFAULT_SECRET) {
                throw new ErrorException("auth.secret_key 仍为示例默认值,请设置随机密钥后再启用认证");
            }
        }
        $this->authConfig = $authConfig;
    }

    /**
     * 验证密码是否正确
     * @param $password
     * @return false|string
     */
    public function verifyAuth(string $password, string $appKey)
    {
        $this->assertSecureTransport();
        $this->throttleLogin();
        $authConfig = $this->authConfig;
        if (!empty($appKey)) {
            $currentAppConfig = Helper::getCurrentAppConfig($appKey);
            $currentApp  = $currentAppConfig['appConfig'];
            if (!empty($currentApp) && !empty($currentApp['password'])) {
                // 应用密码(前端提交 md5(明文),这里保持 md5 协议不变,仅改用恒定时间比较)
                if (hash_equals(md5($currentApp['password']), (string)$password)) {
                    $this->clearLoginFailures();
                    return $this->createToken($currentApp['password']);
                }
                throw new ErrorException("password error");
            }
        }
        if ($authConfig['enable']) {
            // 密码验证(前端提交 md5(明文),保持 md5 协议不变,仅改用恒定时间比较)
            if (hash_equals(md5($authConfig['password']), (string)$password)) {
                $this->clearLoginFailures();
                return $this->createToken($authConfig['password']);
            }
            throw new ErrorException("password error");
        }
        return false;
    }

    /**
     * UIC-1: verify a plaintext password (HTTPS required) and issue a token.
     * Legacy verifyAuth keeps the md5 transport for compatibility.
     */
    public function verifyPlain(string $password, string $appKey = ''): string
    {
        $this->assertSecureTransport();
        $this->throttleLogin();
        $authConfig = $this->authConfig;
        if ($appKey !== '') {
            $currentAppConfig = Helper::getCurrentAppConfig($appKey);
            $currentApp = $currentAppConfig['appConfig'] ?? [];
            if (!empty($currentApp['password'])) {
                if (hash_equals((string)$currentApp['password'], $password)) {
                    $this->clearLoginFailures();
                    return $this->createToken($password);
                }
                throw new ErrorException("password error");
            }
        }
        if (!empty($authConfig['enable'])) {
            if (hash_equals((string)$authConfig['password'], $password)) {
                $this->clearLoginFailures();
                return $this->createToken($password);
            }
            throw new ErrorException("password error");
        }
        throw new ErrorException("password error");
    }

    /**
     * 分享密码登录:password 存的是 md5(明文),前端提交的也是 md5(明文)
     */
    public function verifySharePassword(string $storedDigest, string $submittedDigest): string
    {
        $this->assertSecureTransport();
        $this->throttleLogin();
        if ($storedDigest === '' || !hash_equals($storedDigest, $submittedDigest)) {
            throw new ErrorException("password error");
        }
        $this->clearLoginFailures();
        return $this->createToken($storedDigest);
    }

    /**
     * 登录尝试限流:同一 IP 每分钟固定窗口,0 表示关闭
     * 先自增再校验,避免并发下 get/set 的竞态绕过
     */
    public function throttleLogin(): void
    {
        $limit = (int)$this->authConfig['login_rate_limit'];
        if ($limit <= 0) {
            return;
        }
        $count = (new Cache(['expire' => 120]))->increment($this->loginBucket());
        if ($count > $limit) {
            throw new ErrorException('too many login attempts, try again later');
        }
    }

    public function clearLoginFailures(): void
    {
        if ((int)$this->authConfig['login_rate_limit'] <= 0) {
            return;
        }
        (new Cache(['expire' => 120]))->delete($this->loginBucket());
    }

    protected function loginBucket(): string
    {
        $ip = isset($_SERVER['REMOTE_ADDR']) ? (string)$_SERVER['REMOTE_ADDR'] : 'cli';
        // 只有显式信任反向代理时才使用转发头,且只取最左侧的合法 IP
        if (!empty($this->authConfig['trust_proxy'])) {
            $forwarded = explode(',', (string)($_SERVER['HTTP_X_FORWARDED_FOR'] ?? ''));
            $candidate = trim($forwarded[0]);
            if (filter_var($candidate, FILTER_VALIDATE_IP) !== false) {
                $ip = $candidate;
            }
        }
        return 'auth/login/' . md5($ip) . '/' . (int)floor(time() / 60);
    }

    /**
     * 密码登录只允许 HTTPS;legacy 路由提交的 md5 摘要同样可作为凭证重放。
     * 本机回环地址例外,便于本地开发。
     */
    protected function assertSecureTransport(): void
    {
        if (PHP_SAPI === 'cli' || empty($this->authConfig['require_https'])) {
            return;
        }
        if (!empty($_SERVER['HTTPS']) && strtolower((string)$_SERVER['HTTPS']) !== 'off') {
            return;
        }
        if (strtolower((string)($_SERVER['REQUEST_SCHEME'] ?? '')) === 'https') {
            return;
        }
        if ((string)($_SERVER['SERVER_PORT'] ?? '') === '443') {
            return;
        }
        if (!empty($this->authConfig['trust_proxy'])) {
            $forwarded = explode(',', (string)($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? ''));
            if (strtolower(trim($forwarded[0])) === 'https') {
                return;
            }
        }
        $remote = (string)($_SERVER['REMOTE_ADDR'] ?? '');
        if (in_array($remote, ['127.0.0.1', '::1'], true)) {
            return;
        }
        throw new ErrorException('password login requires HTTPS; set auth.require_https=false only for a trusted network');
    }

    /**
     * 验证token是否可用
     * @param $request
     * @return bool
     */
    public function checkAuth($params=[]): bool
    {
        $authConfig = $this->authConfig;
        $token = !empty($params['token'])?$params['token']:"";
        $appKey = !empty($params['appKey'])?$params['appKey']:"";
        if (!empty($appKey)) {
            $currentAppConfig = Helper::getCurrentAppConfig($appKey);
            $currentApp  = $currentAppConfig['appConfig'];
            if (!empty($currentApp) && !empty($currentApp['password'])) {
                if (empty($token)) {
                    throw new ErrorException("token not found");
                }
                // 应用密码
                if ($this->checkToken($token, $currentApp['password'])) {
                    return true;
                } else {
                    throw new ErrorException("token error");
                }
            } else if (empty($authConfig['enable'])) {
                return true;
            }
        }
        if($authConfig['enable'] && empty($token)){
            throw new ErrorException("token not found");
        }else if (!empty($token) && !$this->checkToken($token, "")  && $authConfig['enable']) {
            throw new ErrorException("token error");
        }
        return true;
    }


    /**
     * 创建 token:nonce + 口令 HMAC 证明 + 过期时间,整体再由 secret_key 签名。
     * token 中不含口令或口令摘要,格式对客户端不透明。
     */
    public function createToken(string $password): string
    {
        $secret = $this->tokenSecret();
        $nonce = bin2hex(random_bytes(16));
        $payload = json_encode([
            'n' => $nonce,
            'p' => hash_hmac('sha256', $nonce . '|' . $password, $secret),
            'expire' => time() + (int)$this->authConfig['expire'],
        ], JSON_UNESCAPED_SLASHES);
        $encoded = static::base64UrlEncode((string)$payload);
        return $encoded . '.' . hash_hmac('sha256', $encoded, $secret);
    }

    /**
     * 验证 token 是否可用
     */
    public function checkToken(string $token, string $password): bool
    {
        if (empty($password)) {
            $password = (string)($this->authConfig['password'] ?? '');
        }
        $secret = (string)($this->authConfig['secret_key'] ?? '');
        if ($secret === '' || $secret === self::DEFAULT_SECRET) {
            return false;
        }
        $parts = explode('.', $token);
        if (count($parts) !== 2 || $parts[0] === '' || $parts[1] === '') {
            return false;
        }
        [$encoded, $signature] = $parts;
        if (!hash_equals(hash_hmac('sha256', $encoded, $secret), $signature)) {
            return false;
        }
        $decoded = static::base64UrlDecode($encoded);
        $data = $decoded === null ? null : json_decode($decoded, true);
        if (!is_array($data)) {
            return false;
        }
        $nonce = (string)($data['n'] ?? '');
        $proof = (string)($data['p'] ?? '');
        $expire = (int)($data['expire'] ?? 0);
        if ($nonce === '' || $proof === '' || $expire <= time()) {
            return false;
        }
        return hash_equals(hash_hmac('sha256', $nonce . '|' . $password, $secret), $proof);
    }

    protected function tokenSecret(): string
    {
        $secret = (string)($this->authConfig['secret_key'] ?? '');
        if ($secret === '' || $secret === self::DEFAULT_SECRET) {
            throw new ErrorException('认证密钥无效:请配置随机 auth.secret_key');
        }
        return $secret;
    }

    protected static function base64UrlEncode(string $value): string
    {
        return rtrim(strtr(base64_encode($value), '+/', '-_'), '=');
    }

    protected static function base64UrlDecode(string $value): ?string
    {
        $remainder = strlen($value) % 4;
        if ($remainder !== 0) {
            $value .= str_repeat('=', 4 - $remainder);
        }
        $decoded = base64_decode(strtr($value, '-_', '+/'), true);
        return $decoded === false ? null : $decoded;
    }

}