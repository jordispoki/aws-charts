import json
import os

CONFIG_FILE = "config.json"

def save_config(region: str = None, vpc_id: str = None):
    """Save the selected region and VPC to a config file."""
    config = load_config()
    if region:
        config['last_region'] = region
    if vpc_id:
        config['last_vpc_id'] = vpc_id
    
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f)

def load_config() -> dict:
    """Load the config from the file."""
    if not os.path.exists(CONFIG_FILE):
        return {}
    try:
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    except:
        return {}
