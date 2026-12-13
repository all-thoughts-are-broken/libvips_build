/* 元数据枚举 + 错误处理 + 统计。
 *
 * 关键点：加载用了 access=sequential，这种图只能从头到尾读一遍，
 * 后面的 vips_avg() / vips_deviate() 会各读一次，所以必须先物化。
 */
#include <vips/vips.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);

    VipsImage *im = vips_image_new_from_file("test.jpg",
                                             "access", VIPS_ACCESS_SEQUENTIAL, NULL);
    if (!im) {
        printf("load failed: %s\n", vips_error_buffer());
        return 1;
    }

    /* 物化：一次算完进内存，之后随便读多少次 */
    VipsImage *flat = vips_image_copy_memory(im);
    g_object_unref(im);
    if (!flat) vips_error_exit(NULL);

    printf("--- metadata ---\n");
    gchar **fields = vips_image_get_fields(flat);
    for (gchar **p = fields; *p; p++) {
        char *str;
        if (vips_image_get_as_string(flat, *p, &str) == 0) {
            if (str && str[0] && strlen(str) < 40)
                printf("%-32s = %s\n", *p, str);
            else
                printf("%-32s = <%s>\n", *p,
                       g_type_name(vips_image_get_typeof(flat, *p)));
            g_free(str);
        }
    }
    g_strfreev(fields);

    /* 错误处理：读一个不存在的文件 */
    VipsImage *bad = vips_image_new_from_file("no-such-file.png", NULL);
    printf("\nbad load returns %p, error buffer: %s\n", (void *) bad, vips_error_buffer());
    vips_error_clear();
    printf("after clear: '%s'\n", vips_error_buffer());

    /* 统计：因为已经物化，这里可以安全地读两遍 */
    double avg, dev;
    if (vips_avg(flat, &avg, NULL) || vips_deviate(flat, &dev, NULL))
        vips_error_exit(NULL);
    printf("\navg=%.2f deviate=%.2f\n", avg, dev);

    g_object_unref(flat);
    vips_shutdown();
    return 0;
}
