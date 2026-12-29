from nvi.features import enabled_features
from nvi.version import VERSION_PATH
from nvi_shared.info import create_info_router

LOGO = r"""
 _   _ ______ _____
| \ | || ___ \_   _|
|  \| || |_/ / | |
| . ` ||    /  | |
| |\  || |\ \ _| |_
\_| \_/\_| \_|\___/

National Referral Index
"""

router = create_info_router("NVI", LOGO, VERSION_PATH, enabled_features)
