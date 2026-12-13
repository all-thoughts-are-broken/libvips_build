#include <vips/vips8>
#include <cstdio>

using namespace vips;

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(nullptr);

    VImage im = VImage::new_from_file("test.jpg");

    // 缩略图：宽 160、高 120，居中裁剪
    VImage thumb = im.thumbnail_image(160,
        VImage::option()->set("height", 120)
                         ->set("crop", VIPS_INTERESTING_CENTRE));
    std::printf("thumb %d x %d\n", thumb.width(), thumb.height());
    thumb.write_to_file("cpp-thumb.jpg", VImage::option()->set("Q", 85));

    // 链式调用：裁剪 -> 缩放 -> 高斯模糊 -> 存 WebP
    VImage out = im
        .crop(40, 20, 200, 160)
        .resize(0.5, VImage::option()->set("kernel", VIPS_KERNEL_LANCZOS3))
        .gaussblur(1.5);
    out.write_to_file("cpp-out.webp", VImage::option()->set("Q", 80));

    std::printf("out   %d x %d\n", out.width(), out.height());
    return 0;
}
