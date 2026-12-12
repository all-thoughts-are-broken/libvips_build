// Consumer smoke test for the static libvips SDK (C++ API).
//
// Proves that <vips/vips8> compiles against the packaged headers and that
// vips-cpp.lib links against vips.lib without any runtime DLL.
#include <vips/vips8>

#include <cstdio>
#include <cstring>
#include <vector>

using namespace vips;

static int failures = 0;

static void check(bool ok, const char *what) {
    std::printf("  %s %s\n", ok ? "ok  " : "FAIL", what);
    if (!ok) {
        failures++;
    }
}

static std::vector<unsigned char> make_ppm(int width, int height) {
    char header[64];
    int header_length = std::snprintf(header, sizeof header, "P6\n%d %d\n255\n", width, height);

    std::vector<unsigned char> buffer(static_cast<size_t>(header_length) +
                                      static_cast<size_t>(width) * height * 3);
    std::memcpy(buffer.data(), header, static_cast<size_t>(header_length));

    unsigned char *p = buffer.data() + header_length;
    for (int y = 0; y < height; y++) {
        for (int x = 0; x < width; x++) {
            *p++ = static_cast<unsigned char>(x * 255 / (width - 1));
            *p++ = static_cast<unsigned char>(y * 255 / (height - 1));
            *p++ = static_cast<unsigned char>((x + y) * 255 / (width + height - 2));
        }
    }
    return buffer;
}

int main(int argc, char **argv) {
    (void) argc;

    if (VIPS_INIT(argv[0])) {
        vips_error_exit(nullptr);
    }

    std::printf("libvips %s (C++ API)\n", VIPS_VERSION_STRING);

    std::vector<unsigned char> ppm = make_ppm(200, 120);

    VImage image = VImage::new_from_buffer(ppm.data(), ppm.size(), "");
    check(image.width() == 200, "VImage::new_from_buffer width");
    check(image.height() == 120, "VImage::new_from_buffer height");

    VImage thumbnail = image.thumbnail_image(50);
    check(thumbnail.width() == 50, "VImage::thumbnail_image(50)");

    void *jpeg = nullptr;
    size_t jpeg_length = 0;
    thumbnail.write_to_buffer(".jpg[Q=88]", &jpeg, &jpeg_length);
    check(jpeg != nullptr && jpeg_length > 256, "VImage::write_to_buffer(.jpg)");

    if (jpeg != nullptr) {
        VImage back = VImage::new_from_buffer(jpeg, jpeg_length, "");
        check(back.width() == 50, "reload JPEG produced by the C++ API");

        void *png = nullptr;
        size_t png_length = 0;
        back.write_to_buffer(".png", &png, &png_length);
        check(png != nullptr && png_length > 8, "VImage::write_to_buffer(.png)");
        if (png != nullptr) {
            check(std::memcmp(png, "\x89PNG\r\n\x1a\n", 8) == 0, "PNG signature");
        }
        g_free(png);
        g_free(jpeg);
    }

    if (vips_error_buffer()[0] != '\0') {
        std::printf("  FAIL libvips error buffer: %s\n", vips_error_buffer());
        failures++;
    }

    vips_shutdown();

    if (failures != 0) {
        std::printf("\n%d check(s) failed\n", failures);
        return 1;
    }
    std::printf("\nall checks passed\n");
    return 0;
}
