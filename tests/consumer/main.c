/* Consumer smoke test for the static libvips SDK (C API).
 *
 * Everything happens in memory: no input files, no output files.  The test
 * fails if a codec that the package claims to ship is missing, if the C API
 * cannot be linked, or if any of the buffer operations misbehave.
 */
#include <vips/vips.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int failures = 0;

static void check(int ok, const char *what) {
    if (ok) {
        printf("  ok   %s\n", what);
    } else {
        printf("  FAIL %s\n", what);
        failures++;
    }
}

/* Build a P6 PPM gradient in memory: always available, needs no external file. */
static unsigned char *make_ppm(int width, int height, size_t *length) {
    size_t pixels = (size_t) width * (size_t) height * 3;
    unsigned char *buffer = malloc(pixels + 64);
    if (buffer == NULL) {
        return NULL;
    }
    int header = snprintf((char *) buffer, 64, "P6\n%d %d\n255\n", width, height);
    unsigned char *p = buffer + header;
    for (int y = 0; y < height; y++) {
        for (int x = 0; x < width; x++) {
            *p++ = (unsigned char) (x * 255 / (width - 1));
            *p++ = (unsigned char) (y * 255 / (height - 1));
            *p++ = (unsigned char) ((x + y) * 255 / (width + height - 2));
        }
    }
    *length = (size_t) header + pixels;
    return buffer;
}

int main(int argc, char **argv) {
    (void) argc;

    if (VIPS_INIT(argv[0])) {
        vips_error_exit(NULL);
    }

    printf("libvips %s (API %d.%d.%d)\n", vips_version_string(),
           vips_version(0), vips_version(1), vips_version(2));

    /* 1. every codec we advertise must be compiled in ------------------- */
    static const char *operations[] = {
        "jpegload_buffer", "jpegsave_buffer",
        "pngload_buffer", "pngsave_buffer",
        "tiffload_buffer", "tiffsave_buffer",
        "webpload_buffer", "webpsave_buffer",
        "thumbnail_buffer",
        "gifload_buffer", "ppmsave", "radsave",
        NULL,
    };
    for (int i = 0; operations[i] != NULL; i++) {
        check(vips_type_find("VipsOperation", operations[i]) != 0, operations[i]);
    }

    /* 2. build an image from memory ------------------------------------- */
    size_t ppm_length = 0;
    unsigned char *ppm = make_ppm(320, 240, &ppm_length);
    check(ppm != NULL, "allocate PPM buffer");
    if (ppm == NULL) {
        return 1;
    }

    VipsImage *image = vips_image_new_from_buffer(ppm, ppm_length, "", NULL);
    check(image != NULL, "load PPM from memory");
    if (image == NULL) {
        vips_error_exit(NULL);
    }
    check(vips_image_get_width(image) == 320, "PPM width == 320");
    check(vips_image_get_height(image) == 240, "PPM height == 240");
    check(vips_image_get_bands(image) == 3, "PPM has 3 bands");

    /* Materialise it: a buffer source is sequential, and the steps below read
       the same image more than once (save, write_to_buffer, resize).  Reading
       a sequential source twice is an error in libvips ("out of order read"). */
    VipsImage *flat = vips_image_copy_memory(image);
    check(flat != NULL, "materialise the PPM image");
    if (flat == NULL) {
        vips_error_exit(NULL);
    }
    g_object_unref(image);
    image = flat;

    /* 3. JPEG round trip ------------------------------------------------ */
    void *jpeg = NULL;
    size_t jpeg_length = 0;
    check(vips_jpegsave_buffer(image, &jpeg, &jpeg_length, "Q", 90, NULL) == 0,
          "save JPEG to memory");
    check(jpeg_length > 512, "JPEG payload is plausible");
    check(((unsigned char *) jpeg)[0] == 0xFF && ((unsigned char *) jpeg)[1] == 0xD8,
          "JPEG starts with SOI marker");

    VipsImage *decoded = vips_image_new_from_buffer(jpeg, jpeg_length, "", NULL);
    check(decoded != NULL, "load JPEG from memory");
    if (decoded != NULL) {
        check(vips_image_get_width(decoded) == 320, "decoded JPEG width");
        check(vips_image_get_format(decoded) == VIPS_FORMAT_UCHAR, "decoded JPEG is uchar");
        g_object_unref(decoded);
    }

    /* 4. thumbnail (resize + load in one step) --------------------------- */
    VipsImage *thumb = NULL;
    check(vips_thumbnail_buffer(jpeg, jpeg_length, &thumb, 64, NULL) == 0,
          "thumbnail_buffer(64)");
    if (thumb == NULL) {
        vips_error_exit(NULL);
    }
    check(vips_image_get_width(thumb) == 64, "thumbnail width == 64");
    check(vips_image_get_height(thumb) == 48, "thumbnail height == 48 (aspect kept)");

    /* Same reason as above: thumbnail_buffer() gives a sequential image and we
       save it three times. */
    VipsImage *thumb_flat = vips_image_copy_memory(thumb);
    check(thumb_flat != NULL, "materialise the thumbnail");
    if (thumb_flat == NULL) {
        vips_error_exit(NULL);
    }
    g_object_unref(thumb);
    thumb = thumb_flat;

    /* 5. every writer we ship ------------------------------------------ */
    void *png = NULL;
    size_t png_length = 0;
    check(vips_pngsave_buffer(thumb, &png, &png_length, NULL) == 0, "save PNG");
    check(png_length > 8 && memcmp(png, "\x89PNG\r\n\x1a\n", 8) == 0, "PNG signature");

    void *webp = NULL;
    size_t webp_length = 0;
    check(vips_webpsave_buffer(thumb, &webp, &webp_length, NULL) == 0, "save WebP");
    check(webp_length > 12 && memcmp(webp, "RIFF", 4) == 0 && memcmp((char *) webp + 8, "WEBP", 4) == 0,
          "WebP RIFF/WEBP signature");

    void *tiff = NULL;
    size_t tiff_length = 0;
    check(vips_tiffsave_buffer(thumb, &tiff, &tiff_length, NULL) == 0, "save TIFF");
    check(tiff_length > 8 && ((memcmp(tiff, "II*\0", 4) == 0) || (memcmp(tiff, "MM\0*", 4) == 0)),
          "TIFF byte-order signature");

    /* 6. generic suffix dispatch ---------------------------------------- */
    void *generic = NULL;
    size_t generic_length = 0;
    check(vips_image_write_to_buffer(image, ".png", &generic, &generic_length, NULL) == 0,
          "vips_image_write_to_buffer(.png)");
    check(generic_length > 8 && memcmp(generic, "\x89PNG\r\n\x1a\n", 8) == 0,
          "generic writer produced PNG");

    /* 7. re-entrant operation on a decoded image ------------------------ */
    VipsImage *resized = NULL;
    if (vips_resize(image, &resized, 0.5, NULL) == 0 && resized != NULL) {
        check(vips_image_get_width(resized) == 160, "vips_resize to 50%");
        g_object_unref(resized);
    } else {
        check(0, "vips_resize to 50%");
    }

    if (vips_error_buffer()[0] != '\0') {
        printf("  FAIL libvips error buffer is not empty: %s\n", vips_error_buffer());
        failures++;
    }

    g_free(jpeg);
    g_free(png);
    g_free(webp);
    g_free(tiff);
    g_free(generic);
    g_object_unref(thumb);
    g_object_unref(image);
    free(ppm);
    vips_shutdown();

    if (failures != 0) {
        printf("\n%d check(s) failed\n", failures);
        return 1;
    }
    printf("\nall checks passed\n");
    return 0;
}
