import time
import glob
import os.path
from huggingface_hub import HfApi

# 261231: I hit 429 which there are too many files. I need to split them into batches.
# Notice that the 1ktar is actually inside latents_vae_sdxl/latents. "/latents" are appended for upload_large_folder.
LOCAL_TAR_FOLDER = "E:/workspace-261225"
HF_TAR_FOLDER = "captions"

HF_REPO_ID = "6DammK9/e621_2024-captions-1ktar"
HF_REPO_TYPE = "dataset"

TOTAL_TAR_COUNT = int(1e3)
EXT_TAR = ".tar"

#https://huggingface.co/docs/huggingface_hub/guides/upload
api = HfApi()

if True:
    first_file = f"{LOCAL_TAR_FOLDER}/{HF_TAR_FOLDER}/0000{EXT_TAR}"
    if os.path.exists(first_file):
        for i in range(10):
            suffix_tar = str(i).zfill(2)
            tar_pattern = f"**/{suffix_tar}*{EXT_TAR}"
            print(tar_pattern)
            #p = glob.glob(f"{LOCAL_TAR_FOLDER}/{HF_TAR_FOLDER}/{tar_pattern}")
            #print(p)
            #raise Exception(1)
            api.upload_large_folder(
                folder_path=LOCAL_TAR_FOLDER,
                repo_id=HF_REPO_ID,
                repo_type=HF_REPO_TYPE,
                allow_patterns=tar_pattern,
            )
            print("Wait 330s for next batch...")
            time.sleep(330)
    else:
        raise Exception(f"Move files and make the first file visible: {first_file}")
