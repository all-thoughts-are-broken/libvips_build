#include <vips/vips.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);

    /* 生成一张渐变测试图，省得依赖外部素材 */
    VipsImage *src, *rgb;
    if (vips_sines(&src, 400, 300, "uchar", TRUE, NULL) ||
        vips_colourspace(src, &rgb, VIPS_INTERPRETATION_sRGB, NULL))
        vips_error_exit(NULL);
    g_object_unref(src);

    if (vips_jpegsave(rgb, "test.jpg", "Q", 90, NULL))
        vips_error_exit(NULL);
    g_object_unref(rgb);

    /* 读回来，看看基本信息 */
    VipsImage *im = vips_image_new_from_file("test.jpg", NULL);
    if (!im) vips_error_exit(NULL);
    printf("size : %d x %d, %d bands\n",
           vips_image_get_width(im), vips_image_get_height(im), vips_image_get_bands(im));
    printf("format: %s\n", vips_enum_nick(VIPS_TYPE_BAND_FORMAT, vips_image_get_format(im)));
    printf("interp: %s\n", vips_enum_nick(VIPS_TYPE_INTERPRETATION, vips_image_get_interpretation(im)));

    /* 存成 PNG，同时存进内存 */
    if (vips_pngsave(im, "test.png", NULL)) vips_error_exit(NULL);

    void *buf; size_t len;
    if (vips_image_write_to_buffer(im, ".webp[Q=80]", &buf, &len, NULL))
        vips_error_exit(NULL);
    printf("webp  : %zu bytes in memory\n", len);
    g_free(buf);
    g_object_unref(im);

    vips_shutdown();
    return 0;
}
