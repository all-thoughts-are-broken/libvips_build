#include <vips/vips.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);
    VipsImage *im = vips_image_new_from_file("test.jpg", NULL);
    if (!im) vips_error_exit(NULL);

    gchar **fields = vips_image_get_fields(im);
    for (gchar **p = fields; *p; p++) {
        char *str;
        if (vips_image_get_as_string(im, *p, &str) == 0) {
            if (str && strlen(str) < 50)
                printf("%-32s = %s\n", *p, str);
            else
                printf("%-32s = <%s>\n", *p, g_type_name(vips_image_get_typeof(im, *p)));
            g_free(str);
        }
    }
    g_strfreev(fields);

    /* 单独取一个 EXIF 字段 */
    const char *make;
    if (vips_image_get_string(im, "exif-ifd0-Orientation", &make) == 0)
        printf("\nOrientation = %s\n", make);

    g_object_unref(im);
    vips_shutdown();
    return 0;
}
