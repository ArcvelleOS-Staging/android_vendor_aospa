#
# SPDX-FileCopyrightText: Paranoid Android
# SPDX-License-Identifier: Apache-2.0
#

# Dex2oat
ifeq ($(TARGET_CPU_VARIANT),cortex-a510)
    override DEX2OAT_TARGET_CPU_VARIANT := cortex-a76
    override DEX2OAT_TARGET_CPU_VARIANT_RUNTIME := cortex-a76
endif

ifeq ($(call is-board-platform-in-list,$(QCOM_BOARD_PLATFORMS)),true)
# Include our Qualcomm Board configuration.
include device/qcom/common/BoardConfigQcom.mk
endif

# Include our private configuration - optional.
-include vendor/aospa-priv/target/board/BoardConfigAOSPAPriv.mk

# Kernel configuration.
include vendor/aospa/target/board/BoardConfigKernel.mk

# Soong
include vendor/aospa/target/board/BoardConfigSoong.mk

# Check the final board layout before advertising vanilla add-on restoration.
# The engine needs uncompressed A/B targets with writable ext4 images.
ifeq ($(ARCVELLE_FLAVOR),vanilla)
ifeq ($(filter true,$(PRODUCT_OTA_FORCE_NON_AB_PACKAGE) $(PRODUCT_VIRTUAL_AB_COMPRESSION) $(BOARD_EXT4_SHARE_DUP_BLOCKS)),)
ifeq ($(filter-out $(AB_OTA_PARTITIONS),system product system_ext vbmeta),)
ifneq ($(and $(filter official stable,$(AOSPA_BUILD_VARIANT)), \
             $(filter true,$(AB_OTA_UPDATER)), \
             $(filter ext4,$(BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE)), \
             $(filter ext4,$(BOARD_PRODUCTIMAGE_FILE_SYSTEM_TYPE)), \
             $(filter ext4,$(BOARD_SYSTEM_EXTIMAGE_FILE_SYSTEM_TYPE)), \
             $(findstring --flags 3 ,$(strip $(BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS)) )),)
# Preserve the default device properties when adding another property file.
TARGET_SYSTEM_PROP := $(or $(TARGET_SYSTEM_PROP),$(wildcard $(TARGET_DEVICE_DIR)/system.prop))
TARGET_SYSTEM_PROP += vendor/aospa/target/board/ota_addons.prop
endif
endif
endif
endif
