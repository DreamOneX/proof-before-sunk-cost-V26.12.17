#include <stdio.h>
#include <stdlib.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include FT_LCD_FILTER_H
#include FT_MODULE_H

int main(int argc, char **argv) {
    FT_Library library;
    FT_Face face;
    FT_Init_FreeType(&library);
    unsigned int version = argc > 1 ? atoi(argv[1]) : 40;
    FT_Property_Set(library, "truetype", "interpreter-version", &version);
    FT_New_Face(library, "/mnt/c/Windows/Fonts/msyh.ttc", 0, &face);
    FT_Set_Pixel_Sizes(face, 0, 15);
    int mode = argc > 2 ? atoi(argv[2]) : 0;
    FT_Library_SetLcdFilter(library, mode == 0 ? FT_LCD_FILTER_DEFAULT : mode == 1 ? FT_LCD_FILTER_LIGHT : FT_LCD_FILTER_NONE);
    char *characters = "0123456789abcdef";
    printf("{");
    for (int index = 0; characters[index]; index++) {
        FT_Int32 flags = FT_LOAD_TARGET_LCD;
        if (mode == 3) flags |= FT_LOAD_NO_HINTING;
        if (mode >= 4) {
            double ratio = argc > 3 ? atof(argv[3]) : 1.0;
            if (argc > 4) {
                FT_Set_Transform(face, NULL, NULL);
                FT_Load_Char(face, characters[index], FT_LOAD_NO_HINTING);
                double native = (double)face->glyph->advance.x / 64;
                double rounded = characters[index] == 'a' || characters[index] == 'c' ? 8 : characters[index] == 'b' || characters[index] == 'd' ? 10 : characters[index] == 'f' ? 5 : 9;
                ratio *= rounded / native;
            }
            FT_Matrix matrix = {(FT_Fixed)(6 * 65536 * ratio), 0, 0, 65536};
            FT_Set_Transform(face, &matrix, NULL);
            flags = mode == 4 ? FT_LOAD_TARGET_LCD : mode == 5 ? FT_LOAD_TARGET_NORMAL : mode == 6 ? FT_LOAD_TARGET_MONO : mode == 8 ? FT_LOAD_TARGET_LIGHT : mode == 9 ? FT_LOAD_TARGET_LCD | FT_LOAD_FORCE_AUTOHINT : FT_LOAD_NO_HINTING;
        }
        FT_Load_Char(face, characters[index], flags);
        FT_Render_Glyph(face->glyph, mode >= 4 ? FT_RENDER_MODE_MONO : FT_RENDER_MODE_LCD);
        FT_GlyphSlot slot = face->glyph;
        printf("%s\"%c\":{\"left\":%d,\"top\":%d,\"advance\":%ld,\"pixels\":[", index ? "," : "", characters[index], slot->bitmap_left, slot->bitmap_top, slot->advance.x);
        for (unsigned int row = 0; row < slot->bitmap.rows; row++) {
            printf("%s[", row ? "," : "");
            for (unsigned int column = 0; column < slot->bitmap.width; column++) {
                int value = mode >= 4 ? ((slot->bitmap.buffer[row * slot->bitmap.pitch + column / 8] >> (7 - column % 8)) & 1) * 255 : slot->bitmap.buffer[row * slot->bitmap.pitch + column];
                printf("%s%d", column ? "," : "", value);
            }
            printf("]");
        }
        printf("]}");
    }
    printf("}");
    FT_Done_Face(face);
    FT_Done_FreeType(library);
    return 0;
}
