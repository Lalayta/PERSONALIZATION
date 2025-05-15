import json
from pathlib import Path
from typing import Dict, Any


class Config:
    def __init__(self, api_name: str = "api_config", config_path: str = "config.json"):
        """
        直接指定使用的API配置
        :param api_name: 配置名称（api_config/gpt_config）
        :param config_path: 配置文件路径
        """
        self.config_path = Path(config_path).absolute()
        self.api_name = api_name
        self._load_config()

    def _load_config(self) -> None:
        """加载指定API配置"""
        try:
            if not self.config_path.exists():
                raise FileNotFoundError(f"配置文件不存在: {self.config_path}")

            with open(self.config_path, 'r', encoding='utf-8') as f:
                config_data: Dict[str, Any] = json.load(f)

            # 获取指定API配置
            if self.api_name not in config_data:
                available = [k for k in config_data.keys() if k.endswith("_config")]
                raise ValueError(f"配置名 {self.api_name} 不存在，可用配置: {available}")

            self.api_config = config_data[self.api_name]
            self._validate_api_config()

            # 加载提示词模板
            self.system_prompt = config_data.get("system_prompt", "")
            self.user_prompt = config_data.get("user_prompt", "")

            if not all([self.system_prompt, self.user_prompt]):
                raise ValueError("提示词模板配置不完整")

        except json.JSONDecodeError as e:
            raise ValueError(f"配置文件格式错误: {str(e)}") from e

    def _validate_api_config(self) -> None:
        """验证必要API参数"""
        required_keys = ["base_url", "model", "headers"]
        missing = [k for k in required_keys if k not in self.api_config]
        if missing:
            raise ValueError(f"{self.api_name} 缺少必要参数: {missing}")

        if "Content-Type" not in self.api_config["headers"]:
            raise ValueError(f"{self.api_name} headers必须包含Content-Type")

    @property
    def config(self) -> Dict:
        """获取当前API配置"""
        return self.api_config


if __name__ == "__main__":
    # 示例1：使用默认API配置
    try:
        config1 = Config(api_name="api_config")
        print("[API配置1]")
        print(f"模型: {config1.config['model']}")
        print(f"BaseURL: {config1.config['base_url']}\n")
    except Exception as e:
        print(f"配置1加载失败: {str(e)}")

    # 示例2：显式指定GPT配置
    try:
        config2 = Config(api_name="gpt_config")
        print("[API配置2]")
        print(f"模型: {config2.config['model']}")
        print(f"BaseURL: {config2.config['base_url']}")
        print(f"OpenID: {config2.config['headers']['Open-ID'][:6]}****")  # 敏感信息脱敏
    except Exception as e:
        print(f"配置2加载失败: {str(e)}")