#include <vips/vips.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);

    /* 1. 文件名里的加载选项：[shrink=2] 走 libjpeg 的 DCT 缩放 */
    VipsImage *im = vips_image_new_from_file("test.jpg[shrink=2]", NULL);
    printf("shrink=2 -> %d x %d\n", vips_image_get_width(im), vips_image_get_height(im));

    /* 2. 文件名里的保存选项 */
    if (vips_image_write_to_file(im, "fast.jpg[Q=70,strip]", NULL)) vips_error_exit(NULL);

    /* 3. 数组参数必须传 VipsArrayDouble*，裸 double 会错位 */
    VipsImage *pad;
    VipsArrayDouble *bg = vips_array_double_newv(1, 128.0);
    if (vips_embed(im, &pad, 5, 5,
                   vips_image_get_width(im) + 10, vips_image_get_height(im) + 10,
                   "extend", VIPS_EXTEND_BACKGROUND, "background", bg, NULL))
        vips_error_exit(NULL);
    vips_area_unref(VIPS_AREA(bg));
    printf("embed  -> %d x %d\n", vips_image_get_width(pad), vips_image_get_height(pad));

    /* 4. 后缀字符串里带选项，用于写内存 */
    void *buf; size_t len;
    if (vips_image_write_to_buffer(im, ".jpg[Q=60]", &buf, &len, NULL)) vips_error_exit(NULL);
    printf("buffer -> %zu bytes\n", len);
    g_free(buf);

    g_object_unref(pad); g_object_unref(im);
    vips_shutdown();
    return 0;
}
