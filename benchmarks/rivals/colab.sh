#!/bin/bash
# A Colab GPU runtime (or another NVIDIA server without a screen) made ready for the browser benchmark: source colab.sh
# The driver's graphics libraries are there, but nothing tells the Vulkan and EGL loaders about them.
nv=$(dirname "$(find / -name 'libGLX_nvidia.so.0' -not -path '/proc/*' 2>/dev/null | head -1)")
[ -f "$nv/libGLX_nvidia.so.0" ] || { echo "NOT RUN: no libGLX_nvidia.so.0 on this machine"; return 1 2>/dev/null || exit 1; }
icd=/tmp/tria-nvidia; mkdir -p $icd
echo "{\"file_format_version\":\"1.0.0\",\"ICD\":{\"library_path\":\"$nv/libGLX_nvidia.so.0\",\"api_version\":\"1.3.0\"}}" > $icd/vulkan.json
echo "{\"file_format_version\":\"1.0.0\",\"ICD\":{\"library_path\":\"$nv/libEGL_nvidia.so.0\"}}" > $icd/egl.json
export LD_LIBRARY_PATH="$nv:$LD_LIBRARY_PATH" VK_ICD_FILENAMES=$icd/vulkan.json VK_DRIVER_FILES=$icd/vulkan.json __EGL_VENDOR_LIBRARY_FILENAMES=$icd/egl.json
# Asked one by one: `command -v a b` is content with either.
(command -v vulkaninfo && command -v xvfb-run) >/dev/null || (apt-get -qq update; apt-get -qq install -y vulkan-tools libvulkan1 libegl1 libgles2 xvfb) >/dev/null 2>&1
# On a fresh machine /dev/nvidia-modeset is missing, and a browser cannot make it. The first Vulkan program does.
vulkaninfo --summary > /dev/null 2>&1 || true
# A card that is little asked slows down, by up to five times from one run to the next. Hold it, at a clock it can keep.
nvidia-smi --lock-gpu-clocks=1200,1200 | head -1 || echo "the clock of this card is not ours to hold, see clockMHz in the rows"
