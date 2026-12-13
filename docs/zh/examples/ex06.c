#include <vips/vips.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);

    VipsImage *base, *overlay, *rgb, *out;
    if (vips_black(&base, 300, 200, "bands", 3, NULL) ||
        vips_sines(&overlay, 300, 200, "uchar", TRUE, NULL) ||
        vips_colourspace(overlay, &rgb, VIPS_INTERPRETATION_sRGB, NULL))
        vips_error_exit(NULL);

    VipsImage *in[] = { base, rgb };
    int mode[] = { VIPS_BLEND_MODE_OVER, VIPS_BLEND_MODE_ADD };

    if (vips_composite(in, &out, 2, mode, "compositing-space", VIPS_INTERPRETATION_sRGB, NULL))
        vips_error_exit(NULL);
    printf("composite: %d x %d, %d bands\n",
           vips_image_get_width(out), vips_image_get_height(out), vips_image_get_bands(out));

    /* 直方图 + 中值滤波 */
    VipsImage *hist, *denoised;
    if (vips_hist_find(rgb, &hist, NULL) ||
        vips_median(rgb, &denoised, 3, NULL))
        vips_error_exit(NULL);
    printf("histogram: %d x %d (%s)\n",
           vips_image_get_width(hist), vips_image_get_height(hist),
           vips_enum_nick(VIPS_TYPE_INTERPRETATION, vips_image_get_interpretation(hist)));

    if (vips_pngsave(out, "composite.png", NULL)) vips_error_exit(NULL);
    g_object_unref(hist); g_object_unref(denoised);
    g_object_unref(out); g_object_unref(rgb); g_object_unref(overlay); g_object_unref(base);
    vips_shutdown();
    return 0;
}
