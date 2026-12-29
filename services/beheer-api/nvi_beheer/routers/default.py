from nvi_beheer.features import enabled_features
from nvi_beheer.version import VERSION_PATH
from nvi_shared.info import create_info_router

LOGO = r""" 
 _   _ _   _ _____  ______      _                       ___  ______ _____ 
| \ | | | | |_   _| | ___ \    | |                     / _ \ | ___ \_   _|
|  \| | | | | | |   | |_/ / ___| |__   ___  ___ _ __  / /_\ \| |_/ / | |  
| . ` | | | | | |   | ___ \/ _ \ '_ \ / _ \/ _ \ '__| |  _  ||  __/  | |  
| |\  \ \_/ /_| |_  | |_/ /  __/ | | |  __/  __/ |    | | | || |    _| |_ 
\_| \_/\___/ \___/  \____/ \___|_| |_|\___|\___|_|    \_| |_/\_|    \___/ 
                                                                          
NVI Beheer API
"""

router = create_info_router("NVI Beheer API", LOGO, VERSION_PATH, enabled_features)
