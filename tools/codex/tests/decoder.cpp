// SPDX-License-Identifier: GPL-2.0-or-later
#include <cstdio>
#include <fstream>
#include <iterator>
#include <vector>
#include "codec_api.h"

// One locally generated AVC baseline frame from decoder.py.
int main() {
    std::ifstream file("test.h264", std::ios::binary);
    const std::vector<unsigned char> nal{std::istreambuf_iterator<char>(file), {}};
    ISVCDecoder *decoder = nullptr;
    if (nal.empty() || WelsCreateDecoder(&decoder) != 0 || !decoder) return 1;
    SDecodingParam opt = {};
    opt.sVideoProperty.eVideoBsType = VIDEO_BITSTREAM_AVC;
    opt.uiTargetDqLayer = 255;
    opt.eEcActiveIdc = ERROR_CON_DISABLE;
    if (decoder->Initialize(&opt)) return 2;
    SBufferInfo info = {};
    unsigned char *frame[3] = {nullptr};
    auto status = decoder->DecodeFrameNoDelay(nal.data(), nal.size(), frame, &info);
    if (status != dsErrorFree || info.iBufferStatus != 1) return 3;
    const auto &buffer = info.UsrData.sSystemBuffer;
    if (buffer.iWidth != 128 || buffer.iHeight != 128) return 4;
    std::ofstream result("decoded.yuv", std::ios::binary);
    for (int i = 0; i < 3; ++i) {
        if (!frame[i]) return 5;
        int side = i == 0 ? 128 : 64;
        int stride = buffer.iStride[i == 0 ? 0 : 1];
        for (int j = 0; j < side; ++j) {
            result.write(reinterpret_cast<char *>(frame[i] + j * stride), side);
        }
    }
    if (!result) return 6;
    decoder->Uninitialize();
    WelsDestroyDecoder(decoder);
    puts("Decoded 128x128 I420 frame via the vendored decoder");
}
