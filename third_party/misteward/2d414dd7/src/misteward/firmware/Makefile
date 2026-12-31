# Built by misteward.gen, with LiteX's own rules and libraries
include $(BUILD_DIR)/software/include/generated/variables.mak
include $(SOC_DIRECTORY)/software/common.mak
OUT  = $(BUILD_DIR)/misteward
OBJ  = $(addprefix $(OUT)/,crt0.o main.o drive.o mister.o input.o ff.o ffunicode.o)
VPATH = $(CPU_DIRECTORY):$(BUILD_DIR)/fatfs/libfatfs
# Our FatFs with exFAT comes before the one in LiteX
CFLAGS := -I$(BUILD_DIR)/fatfs $(CFLAGS)
.RECIPEPREFIX = >

$(BUILD_DIR)/misteward.bin: $(BUILD_DIR)/misteward.elf
> $(OBJCOPY) -O binary $< $@
$(BUILD_DIR)/misteward.elf: $(OBJ) linker.ld
> $(CC) $(LDFLAGS) -T linker.ld -N -o $@ $(OBJ) $(PACKAGES:%=-L$(BUILD_DIR)/software/%) \
>     -Wl,--start-group $(LIBS:lib%=-l%) -Wl,--end-group -Wl,--gc-sections -Wl,-Map,$@.map
$(OUT)/%.o: %.c | $(OUT)
> $(compile)
$(OUT)/%.o: %.S | $(OUT)
> $(assemble)
$(OUT):
> mkdir -p $@
