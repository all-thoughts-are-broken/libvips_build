#include <vips/vips.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);

    VipsImage *thumb;
    if (vips_thumbnail("test.jpg", &thumb, 160,
                       "height", 120,
                       "crop", VIPS_INTERESTING_ATTENTION,
                       "size", VIPS_SIZE_BOTH,
                       NULL))
        vips_error_exit(NULL);

    printf("thumb: %d x %d\n", vips_image_get_width(thumb), vips_image_get_height(thumb));
    if (vips_jpegsave(thumb, "thumb.jpg", "Q", 85, "strip", TRUE, NULL))
        vips_error_exit(NULL);

    /* 只按高度、不放大、保持宽高比 */
    VipsImage *byheight;
    if (vips_thumbnail("test.jpg", &byheight, 90,
                       "height", 90, "size", VIPS_SIZE_DOWN, NULL))
        vips_error_exit(NULL);
    printf("by h : %d x %d\n", vips_image_get_width(byheight), vips_image_get_height(byheight));

    g_object_unref(byheight);
    g_object_unref(thumb);
    vips_shutdown();
    return 0;
}
