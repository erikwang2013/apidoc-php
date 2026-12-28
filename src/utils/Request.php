<?php

namespace erikwang2013\apidoc\utils;
use Exception;
class Request
{
    protected $get = [];

    protected $post = [];

    protected $method = "GET";

    public function __construct()
    {
        $this->get = $_GET;
        $this->post = $_POST;
        $this->method = !empty($_SERVER['REQUEST_METHOD'])?$_SERVER['REQUEST_METHOD']:"";
    }

    public function get(){
        return $this->get;
    }

    public function post(){
        return $this->post;
    }

    public function input(){
        $input = file_get_contents('php://input');
        $inputObj = json_decode($input);
        return Helper::objectToArray($inputObj);
    }

    public function header(string $name): string
    {
        $key = 'HTTP_' . strtoupper(str_replace('-', '_', $name));
        if (!empty($_SERVER[$key])) {
            return (string)$_SERVER[$key];
        }
        if (function_exists('getallheaders')) {
            foreach ((array)getallheaders() as $headerName => $value) {
                if (strcasecmp((string)$headerName, $name) === 0) {
                    return (string)$value;
                }
            }
        }
        return '';
    }

    public function param(){
        $config = ConfigProvider::get();
        if (!empty($config['request_params'])){
            return $config['request_params'];
        }
        $method = !empty($this->method)?$this->method:"GET";
        if ($method == "GET"){
            return $this->get;
        }
        $input = $this->input();
        // 空/非法 JSON body 归一为空数组,避免下游把 null/标量当参数数组用
        return is_array($input) ? $input : [];
    }

}