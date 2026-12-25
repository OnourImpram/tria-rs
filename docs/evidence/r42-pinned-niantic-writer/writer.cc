// R42 test-only actual upstream writer driver. No Apple code, model, or assets.
// Build later against exact Niantic commit affd0ecea7fbb4c265ee119475af7ee5b2997482.
#include "load-spz.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

bool near(float a, float b) {
    return std::isfinite(a) && std::abs(a - b) <= 2e-6f;
}

void verify_array(const std::vector<float>& observed,
                  const std::vector<float>& expected, const char* message) {
    require(observed.size() == expected.size(), message);
    for (std::size_t i = 0; i < expected.size(); ++i)
        require(near(observed[i], expected[i]), message);
}

std::vector<float> expected_sh() {
    std::vector<float> sh(90, 0.0f);
    auto set = [&](std::size_t p, std::size_t channel, std::size_t k, float c) {
        sh[p * 45 + k * 3 + channel] = c;
    };
    set(0,0,1,.23f); set(0,0,3,.34f); set(0,0,11,.23f);
    set(0,1,0,-.21f); set(0,1,5,-.23f); set(0,1,8,.14f);
    set(0,2,2,.14f); set(0,2,6,.14f); set(0,2,12,-.34f);
    set(1,0,0,-.13f); set(1,0,4,.23f); set(1,0,13,.12f);
    set(1,1,1,.37f); set(1,1,7,.36f); set(1,1,10,-.23f);
    set(1,2,2,-.19f); set(1,2,3,-.36f); set(1,2,14,.36f);
    return sh;
}

void emit(const spz::GaussianCloud& g, const spz::PackOptions& options,
          const std::string& directory, const char* mode) {
    std::vector<std::uint8_t> bytes;
    require(spz::saveSpz(g, options, &bytes), "upstream writer failed");
    require(!bytes.empty() && bytes.size() <= 4096, "unexpected writer output size");
    std::ofstream out(directory + "/" + mode + ".spz",
                      std::ios::binary | std::ios::out | std::ios::trunc);
    require(out.good(), "cannot create output");
    out.write(reinterpret_cast<const char*>(bytes.data()),
              static_cast<std::streamsize>(bytes.size()));
    out.close();
    require(!out.fail(), "cannot finish output");
    std::cout << "R42_WRITER_OUTPUT mode=" << mode << " bytes=" << bytes.size() << '\n';
}
} // namespace

int main(int argc, char** argv) {
    try {
        require(argc == 3, "usage: witness input.ply existing-empty-output-directory");
        const std::uint16_t endian = 1;
        require(*reinterpret_cast<const unsigned char*>(&endian) == 1, "little-endian host required");
        const spz::UnpackOptions unpack;
        require(unpack.to == spz::CoordinateSystem::UNSPECIFIED, "unexpected input basis default");
        spz::GaussianCloud cloud = spz::loadSplatFromPly(argv[1], unpack);
        require(cloud.numPoints == 2 && cloud.shDegree == 3, "unexpected source count/degree");
        // Independently named source columns. Validate actual official loader mapping,
        // before the library writer runs, rather than treating an empty output as success.
        verify_array(cloud.positions, {
            1536.25f/4096.f, -2560.25f/4096.f, 4608.25f/4096.f,
            -5120.25f/4096.f, 2048.25f/4096.f, -3584.25f/4096.f
        }, "position mapping");
        verify_array(cloud.scales, {-2.25f,-1.1875f,-3.015625f,-1.75f,-2.546875f,-.875f},
                     "log-scale mapping");
        verify_array(cloud.rotations, {
            .1f,-.4f,std::sqrt(.19f),.8f, -.9f,-.2f,std::sqrt(.0875f),.25f
        }, "WXYZ-to-XYZW mapping");
        verify_array(cloud.alphas, {0.f,std::log(3.f)}, "opacity-logit mapping");
        verify_array(cloud.colors, {.3f,-.4f,.7f,-.6f,.2f,-.1f}, "DC mapping");
        verify_array(cloud.sh, expected_sh(), "channel-major-to-basis-major mapping");
        std::cout << "R42_WRITER_INPUT count=2 degree=3 mapping=verified\n";

        // FLiTo's pinned adapter explicitly picks version3, AA=true, leaving the
        // coordinate option unspecified. This driver calls the same official
        // backend, without importing or executing any FLiTo code.
        spz::PackOptions options;
        require(options.from == spz::CoordinateSystem::UNSPECIFIED &&
                options.version == 4 && options.sh1Bits == 5 && options.shRestBits == 4,
                "unexpected exact-pinned writer defaults");
        cloud.antialiased = true;
        options.version = 3;
        emit(cloud, options, argv[2], "v3-raw-aa");
        cloud.antialiased = false;
        emit(cloud, options, argv[2], "v3-raw-noaa");
        cloud.antialiased = true;
        options.from = spz::CoordinateSystem::RDF;
        emit(cloud, options, argv[2], "v3-rdf-aa");
        // Explicit control: unmodified default version is *not* the v3 route.
        emit(cloud, spz::PackOptions{}, argv[2], "v4-default");
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "R42_WRITER_ERROR " << e.what() << '\n';
        return 1;
    }
}
