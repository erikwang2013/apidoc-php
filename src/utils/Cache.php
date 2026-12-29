<?php

declare (strict_types = 1);

namespace erikwang2013\apidoc\utils;

/**
 * 文件缓存类
 */
class Cache
{
    /**
     * 配置参数
     * @var array
     */
    protected $options = [
        'expire'        => 0,
        'cache_subdir'  => true,
        'prefix'        => '',
        'path'          => '',
        'hash_type'     => 'md5',
        'data_compress' => false,
        'serialize'     => [],
    ];

    /**
     * 架构函数
     * @param array $options 参数
     */
    public function __construct( array $options = [])
    {
        if (!empty($options)) {
            $this->options = array_merge($this->options, $options);
        }

        if (empty($this->options['path'])) {
            // 默认目录与配置的 cache.folder 保持一致(默认 apidoc),
            // 避免写入用默认目录、而 ApiShare/Controller 按 folder 读路径导致分叉
            $folder = 'apidoc';
            try {
                $config = ConfigProvider::get();
                if (!empty($config['cache']['folder'])) {
                    $folder = trim((string)$config['cache']['folder'], "/\\");
                }
            } catch (\Throwable $e) {
                // 配置未初始化时使用默认目录
            }
            $this->options['path'] = APIDOC_STORAGE_PATH .'/'. $folder;
        }

        if (substr($this->options['path'], -1) != DIRECTORY_SEPARATOR) {
            $this->options['path'] .= DIRECTORY_SEPARATOR;
        }
    }

    /**
     * 取得变量的存储文件名
     * @access public
     * @param string $name 缓存变量名
     * @return string
     */
    public function getCacheKey(string $name): string
    {
        // 清洗路径:反斜杠归一为 /,丢弃空段,段内 .. 替换为 _
        // 哈希取清洗前的原始键,避免不同键清洗后碰撞到同一缓存文件
        $original = str_replace('\\', '/', $name);
        $segments = [];
        foreach (explode('/', $original) as $segment) {
            if ($segment === '') {
                continue;
            }
            $segments[] = str_replace('..', '_', $segment);
        }
        $name = implode('/', $segments);
        $name = $name."_".hash($this->options['hash_type'], $original);

        if ($this->options['prefix']) {
            $name = $this->options['prefix'] . DIRECTORY_SEPARATOR . $name;
        }

        return $this->options['path'] . $name . '.php';
    }

    /**
     * 在跨进程文件锁内执行回调(用于先读后写的限流/会话索引)
     * @param string $name 锁名
     * @param callable $callback
     * @return mixed
     */
    public function withLock(string $name, callable $callback)
    {
        $dir = rtrim($this->options['path'], '/\\');
        if (!is_dir($dir)) {
            @mkdir($dir, 0755, true);
        }
        $lock = @fopen($dir . '/' . $name . '.lock', 'c');
        if ($lock === false) {
            return $callback();
        }
        try {
            flock($lock, LOCK_EX);
            return $callback();
        } finally {
            flock($lock, LOCK_UN);
            fclose($lock);
        }
    }

    /**
     * 序列化数据
     * @access protected
     * @param mixed $data 缓存数据
     * @return string
     */
    protected function serialize($data): string
    {
        if (is_numeric($data)) {
            return (string) $data;
        }

        $serialize = $this->options['serialize'][0] ?? "serialize";

        return $serialize($data);
    }


    /**
     * 反序列化数据
     * @access protected
     * @param string $data 缓存数据
     * @return mixed
     */
    protected function unserialize($data)
    {
        if (is_numeric($data)) {
            return $data;
        }

        $unserialize = $this->options['serialize'][1] ?? "unserialize";

        if ($unserialize === 'unserialize') {
            return unserialize($data, ['allowed_classes' => false]);
        }

        return $unserialize($data);
    }


    /**
     * 获取有效期
     * @access protected
     * @param integer|DateTimeInterface|DateInterval $expire 有效期
     * @return int
     */
    protected function getExpireTime($expire): int
    {
        return (int) $expire;
    }

    /**
     * 获取缓存数据
     * @param string $name 缓存标识名
     * @return array|null
     */
    protected function getRaw(string $name)
    {
        $filename = $this->getCacheKey($name);

        if (!is_file($filename)) {
            return;
        }

        $content = @file_get_contents($filename);

        if (false !== $content) {
            $expire = (int) substr($content, 8, 12);
            $createTime = filemtime($filename);
            if (0 != $expire && time() - $expire > $createTime) {
                //缓存过期删除缓存文件
                DirAndFile::unlink($filename);
                return;
            }

            $content = substr($content, 32);

            if ($this->options['data_compress'] && function_exists('gzcompress')) {
                //启用数据压缩
                $content = gzuncompress($content);
            }

            return is_string($content) ? ['content' => $content, 'expire' => $expire,'create_time'=>$createTime] : null;
        }
    }

    /**
     * 读取缓存
     * @access public
     * @param string $name    缓存变量名
     * @param mixed  $default 默认值
     * @return mixed
     */
    public function get($name, $default = null)
    {
        $raw = $this->getRaw($name);

        return is_null($raw) ? $default : $this->unserialize($raw['content']);
    }

    /**
     * 写入缓存
     * @access public
     * @param string        $name   缓存变量名
     * @param mixed         $value  存储数据
     * @param int|\DateTime $expire 有效时间 0为永久
     * @return bool
     */
    public function set($name, $value, $expire = null): bool
    {
        if (is_null($expire)) {
            $expire = $this->options['expire'];
        }

        $expire   = $this->getExpireTime($expire);
        $filename = $this->getCacheKey($name);

        $dir = dirname($filename);

        if (!is_dir($dir) && !@mkdir($dir, 0755, true) && !is_dir($dir)) {
            return false;
        }

        $data = $this->serialize($value);

        if ($this->options['data_compress'] && function_exists('gzcompress')) {
            //数据压缩
            $data = gzcompress($data, 3);
        }

        $data   = "<?php\n//" . sprintf('%012d', $expire) . "\n exit();?>\n" . $data;

        // 先写临时文件再 rename 原子替换,避免并发下读到写了一半的文件;
        // 临时文件名按进程/随机后缀区分,避免同 key 并发写互相覆盖同一个 .tmp
        $tmpFile = $filename . '.' . getmypid() . '.' . bin2hex(random_bytes(4)) . '.tmp';
        $result  = @file_put_contents($tmpFile, $data);

        if ($result !== false && @rename($tmpFile, $filename)) {
            clearstatcache();
            return true;
        }

        DirAndFile::unlink($tmpFile);

        return false;
    }



    /**
     * 原子自增并返回新值;用于登录/中继限流,避免 get/set 竞态
     * @param string $name 缓存变量名
     * @param int $step 步长
     * @param int $expire 有效期(秒),0 使用缓存默认值
     * @return int
     */
    public function increment(string $name, int $step = 1, int $expire = 0): int
    {
        // set() 把 0 当永久,这里 0/负数按文档语义回退到缓存默认 expire
        $expire = $expire > 0 ? $expire : null;
        $dir = rtrim($this->options['path'], '/\\');
        if (!is_dir($dir)) {
            @mkdir($dir, 0755, true);
        }
        // 单个锁文件串行化自增,避免每个限流桶留下一个永久 .lock 文件
        $lock = @fopen($this->options['path'] . '.increment.lock', 'c');
        if ($lock === false) {
            $value = (int)$this->get($name, 0) + $step;
            $this->set($name, $value, $expire);
            return $value;
        }
        try {
            flock($lock, LOCK_EX);
            $value = (int)$this->get($name, 0) + $step;
            $this->set($name, $value, $expire);
            return $value;
        } finally {
            flock($lock, LOCK_UN);
            fclose($lock);
        }
    }

    /**
     * 删除缓存
     * @access public
     * @param string $name 缓存变量名
     * @return bool
     */
    public function delete($name): bool
    {
        return DirAndFile::unlink($this->getCacheKey($name));
    }

}
