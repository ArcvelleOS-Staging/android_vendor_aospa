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

# Physical A/B has a writable inactive slot. Virtual A/B needs v2 snapshots.
ifeq ($(ARCVELLE_FLAVOR):$(AOSPA_SIGNED_KEYS):$(AB_OTA_UPDATER),vanilla:true:true)
ifneq ($(filter official stable,$(AOSPA_BUILD_VARIANT)),)
ifeq ($(filter true,$(PRODUCT_OTA_FORCE_NON_AB_PACKAGE) $(BOARD_EXT4_SHARE_DUP_BLOCKS)),)
ifeq ($(filter-out $(AB_OTA_PARTITIONS),system product system_ext vbmeta),)
_arc_ota_layout := physical
ifneq ($(filter true,$(PRODUCT_VIRTUAL_AB_OTA) $(PRODUCT_VIRTUAL_AB_COMPRESSION)),)
_arc_ota_layout := $(filter true:true:2,$(PRODUCT_VIRTUAL_AB_OTA):$(PRODUCT_VIRTUAL_AB_COMPRESSION):$(PRODUCT_VIRTUAL_AB_COW_VERSION))
endif
ifneq ($(and $(_arc_ota_layout), \
             $(filter ext4,$(BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE)), \
             $(filter ext4,$(BOARD_PRODUCTIMAGE_FILE_SYSTEM_TYPE)), \
             $(filter ext4,$(BOARD_SYSTEM_EXTIMAGE_FILE_SYSTEM_TYPE)), \
             $(findstring --flags 3 ,$(strip $(BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS)) )),)
TARGET_SYSTEM_PROP := $(or $(TARGET_SYSTEM_PROP),$(wildcard $(TARGET_DEVICE_DIR)/system.prop))
TARGET_SYSTEM_PROP += vendor/aospa/target/board/ota_addons.prop
endif
_arc_ota_layout :=
endif
endif
endif
endif
