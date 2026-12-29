from nvi_crypto.features import enabled_features
from nvi_crypto.version import VERSION_PATH
from nvi_shared.info import create_info_router

LOGO = r"""
 _   _ _   _ _____   _____                  _          _____                 _          
| \ | | | | |_   _| /  __ \                | |        /  ___|               (_)         
|  \| | | | | | |   | /  \/_ __ _   _ _ __ | |_ ___   \ `--.  ___ _ ____   ___  ___ ___ 
| . ` | | | | | |   | |   | '__| | | | '_ \| __/ _ \   `--. \/ _ \ '__\ \ / / |/ __/ _ \
| |\  \ \_/ /_| |_  | \__/\ |  | |_| | |_) | || (_) | /\__/ /  __/ |   \ V /| | (_|  __/
\_| \_/\___/ \___/   \____/_|   \__, | .__/ \__\___/  \____/ \___|_|    \_/ |_|\___\___|
                                 __/ | |                                                
                                |___/|_|                                                

NVI Crypto Service
"""

router = create_info_router("NVI Crypto Service", LOGO, VERSION_PATH, enabled_features)
