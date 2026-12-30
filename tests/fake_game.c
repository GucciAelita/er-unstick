/* A stand-in eldenring.exe that lays out the memory the tool looks for.
   args: folder loading ersc eac clear_after_ms */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned char code[0x3000];
static unsigned char game_man[0x2000], field_area[0x100], events[0x100], flags[0x200];
static void *g_game_man = game_man, *g_field_area = field_area, *g_events = events;

static void put_code(size_t at, const char *pattern, void *target) {
    size_t n = 0;
    unsigned char *p = code + at;
    for (const char *s = pattern; *s; s += s[2] ? 3 : 2)
        p[n++] = s[0] == '?' ? 0 : (unsigned char)strtoul(s, NULL, 16);
    int disp = (int)((unsigned char *)target - (p + 7));
    memcpy(p + 3, &disp, 4);
}

static void load_as(const char *dir, const char *name) {
    char from[MAX_PATH], to[MAX_PATH];
    GetSystemDirectoryA(from, MAX_PATH);
    strcat(from, "\\version.dll");
    sprintf(to, "%s\\%s", dir, name);
    if (!CopyFileA(from, to, FALSE) || !LoadLibraryA(to)) exit(2);
}

int main(int argc, char **argv) {
    const char *dir = argv[1];
    int clear_after = atoi(argv[5]), grace = 1000000;
    char path[MAX_PATH];
    if (atoi(argv[3])) load_as(dir, "ersc.dll");
    if (atoi(argv[4])) load_as(dir, "easyanticheat_x64.dll");
    put_code(0x0000, "48 8B 05 ?? ?? ?? ?? 80 B8 ?? ?? ?? ?? 0D 0F 94 C0 C3", &g_game_man);
    put_code(0x1000, "48 8B 3D ?? ?? ?? ?? 49 8B D8 48 8B F2 4C 8B F1 48 85 FF", &g_field_area);
    put_code(0x2000, "48 8B 3D ?? ?? ?? ?? 48 85 FF 74 ?? 48 8B 49", &g_events);
    void *f = flags;
    memcpy(events + 0x28, &f, sizeof f);
    flags[0x113] = (unsigned char)atoi(argv[2]);
    field_area[0x2C + 3] = 10;
    memcpy(game_man + 0xB60, &grace, 4);

    sprintf(path, "%s\\ready", dir);
    fclose(fopen(path, "w"));
    sprintf(path, "%s\\stop", dir);
    DWORD start = GetTickCount();
    while (GetFileAttributesA(path) == INVALID_FILE_ATTRIBUTES) {
        if (clear_after && GetTickCount() - start > (DWORD)clear_after)
            *(volatile unsigned char *)&flags[0x113] = 0;
        Sleep(50);
    }
    sprintf(path, "%s\\result", dir);
    FILE *out = fopen(path, "w");
    volatile unsigned char *m = field_area + 0x2C;
    memcpy(&grace, game_man + 0xB60, 4);
    fprintf(out, "%02x%02x%02x%02x %d", m[0], m[1], m[2], m[3], grace);
    fclose(out);
    return 0;
}
