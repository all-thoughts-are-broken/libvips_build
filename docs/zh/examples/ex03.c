#include <vips/vips.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);

    VipsImage *im = vips_image_new_from_file("test.jpg", NULL);
    if (!im) vips_error_exit(NULL);

    VipsImage *crop, *small, *sharp, *out;
    if (vips_crop(im, &crop, 50, 30, 300, 200, NULL) ||
        vips_resize(crop, &small, 0.5, "kernel", VIPS_KERNEL_LANCZOS3, NULL) ||
        vips_sharpen(small, &sharp, "sigma", 1.2, NULL))
        vips_error_exit(NULL);

    /* 数组参数（VipsArrayDouble）在 C 里要传 VipsArrayDouble* */
    VipsArrayDouble *bg = vips_array_double_newv(3, 255.0, 255.0, 255.0);
    if (vips_embed(sharp, &out,
                   10, 10,
                   vips_image_get_width(sharp) + 20,
                   vips_image_get_height(sharp) + 20,
                   "extend", VIPS_EXTEND_BACKGROUND,
                   "background", bg,
                   NULL))
        vips_error_exit(NULL);
    vips_area_unref(VIPS_AREA(bg));

    if (vips_tiffsave(out, "out.tif", "compression", VIPS_FOREIGN_TIFF_COMPRESSION_DEFLATE,
                      "tile", TRUE, "tile-width", 128, "tile-height", 128, NULL))
        vips_error_exit(NULL);

    printf("out  : %d x %d\n", vips_image_get_width(out), vips_image_get_height(out));

    g_object_unref(out); g_object_unref(sharp); g_object_unref(small); g_object_unref(crop);
    g_object_unref(im);
    vips_shutdown();
    return 0;
}
