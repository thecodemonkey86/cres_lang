/* Die Weiche der Mutanten (mutate_batch.py), eingefügt vor rt_native in der Kopie der Laufzeit: Der Compiler enthält
   je Mutant eine Kopie der geänderten Funktion. Welche läuft, sagt eine Nummer: aus der Datei mutant.txt neben dem
   Programm (fehlt sie: 0, alles wie heute), oder im Stapellauf aus Env::mutSet. Dazu, welche Weichen seit
   Env::mutClear gelaufen sind. mut_functions: Zahl der Funktionen; mut_function[n]: Nummer der Funktion des Mutanten n */
#include "mutants.h"
#ifdef _WIN32
#include <psapi.h>
#endif

static unsigned char mut_runs[mut_functions];
static volatile int64_t mut_active = -1;

/* Ein Mutant kann den Compiler endlos rechnen lassen. Braucht er mehr als MUT_LIMIT Sekunden (sonst 30) Rechenzeit
   oder MUT_GB Gigabyte (sonst 2), endet der Prozess selbst (97, 98), auch wenn niemand mehr auf ihn wartet. Im
   Stapellauf ist bekannt, wie lange dasselbe ohne Mutant dauert; dort genügt das Zwanzigfache, mindestens 5 Sekunden */
static volatile double mut_began = 0, mut_usual = -1;

static double mut_seconds(void)
{
#ifdef _WIN32
    FILETIME a, b, k, u;
    ULARGE_INTEGER x, y;
    if (!GetProcessTimes(GetCurrentProcess(), &a, &b, &k, &u)) {
        return 0;
    }
    x.LowPart = k.dwLowDateTime;
    x.HighPart = k.dwHighDateTime;
    y.LowPart = u.dwLowDateTime;
    y.HighPart = u.dwHighDateTime;
    return (double)(x.QuadPart + y.QuadPart) / 1e7;
#else
    struct timespec t;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t);
    return (double)t.tv_sec + (double)t.tv_nsec / 1e9;
#endif
}

static double mut_gigabytes(void)
{
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS c;
    return GetProcessMemoryInfo(GetCurrentProcess(), &c, sizeof c) ? (double)c.PagefileUsage / (1 << 30) : 0;
#else
    long all = 0, used = 0;
    FILE* f = fopen("/proc/self/statm", "r");
    if (f) {
        if (fscanf(f, "%ld %ld", &all, &used) != 2) {
            used = 0;
        }
        fclose(f);
    }
    return (double)used * (double)sysconf(_SC_PAGESIZE) / (1 << 30);
#endif
}

#ifdef _WIN32
static DWORD WINAPI mut_watch(LPVOID none)
#else
static void* mut_watch(void* none)
#endif
{
    const char* s = getenv("MUT_LIMIT");
    const char* g = getenv("MUT_GB");
    double limit = s && atof(s) > 0 ? atof(s) : 30, size = g && atof(g) > 0 ? atof(g) : 2;
    (void)none;
    for (;;) {
#ifdef _WIN32
        Sleep(50);
#else
        struct timespec t = { 0, 50000000 };
        nanosleep(&t, NULL);
#endif
        if (mut_active > 0) {
            double began = mut_began, most = mut_usual < 0 ? limit : mut_usual < 0.25 ? 5 : mut_usual * 20;
            int slow, big;
            if (most > limit) {
                most = limit;
            }
            slow = mut_seconds() - began > most;
            big = mut_gigabytes() > size;
            if (slow || big) {
                fprintf(stderr, slow ? "mutant %d: more than %g s of computing time\n" : "mutant %d: more than %g GB\n",
                        (int)mut_active, slow ? most : size);
                fflush(stderr);
                _exit(slow ? 97 : 98);
            }
        }
    }
}

static void mut_start(int64_t n)
{
    static int watched = 0;
    double now = mut_active < 0 ? 0 : mut_seconds();
    if (n > 0 && mut_active == 0) {
        mut_usual = now - mut_began;
    }
    mut_began = now;
    mut_active = n;
    if (n > 0 && !watched) {
        watched = 1;
#ifdef _WIN32
        CloseHandle(CreateThread(NULL, 0, mut_watch, NULL, 0, NULL));
#else
        pthread_t t;
        if (pthread_create(&t, NULL, mut_watch, NULL) == 0) {
            pthread_detach(t);
        }
#endif
    }
}

static int64_t mut_from_file(void)
{
    long n = 0;
    FILE* f;
#ifdef _WIN32
    wchar_t path[4096];
    wchar_t* cut;
    DWORD k = GetModuleFileNameW(NULL, path, 4000);
    if (k == 0 || k >= 4000 || (cut = wcsrchr(path, L'\\')) == NULL) {
        return 0;
    }
    wcscpy(cut + 1, L"mutant.txt");
    f = _wfopen(path, L"r");
#else
    char path[4096];
    char* cut;
    ssize_t k = readlink("/proc/self/exe", path, 4000);
    if (k <= 0 || k >= 4000) {
        return 0;
    }
    path[k] = 0;
    if ((cut = strrchr(path, '/')) == NULL) {
        return 0;
    }
    strcpy(cut + 1, "mutant.txt");
    f = fopen(path, "r");
#endif
    if (f) {
        if (fscanf(f, "%ld", &n) != 1) {
            n = 0;
        }
        fclose(f);
    }
    return n;
}

/* Für cresi, das eine Funktion erst übersetzt, wenn sie zum ersten Mal läuft: MUT_LIST nennt eine Datei mit den
   Nummern der Mutanten, MUT_OUT eine Datei für die, deren Übersetzung anders ist. MUT_OUT.run mit der Nummer des
   Prozesses nennt den Mutanten, der gerade übersetzt; endet das Programm dabei, steht er noch dort */
static int mut_count = -1;
static int mut_list[1 << 14];
static unsigned char mut_called[mut_functions];
static FILE* mut_running;

/* Ein Programm mit Threads übersetzt seine Funktionen nacheinander: von Env::mutClear bis zum letzten Mutanten */
#ifdef _WIN32
static SRWLOCK mut_turn = SRWLOCK_INIT;
#define mut_lock() AcquireSRWLockExclusive(&mut_turn)
#define mut_unlock() ReleaseSRWLockExclusive(&mut_turn)
#else
static pthread_mutex_t mut_turn = PTHREAD_MUTEX_INITIALIZER;
#define mut_lock() pthread_mutex_lock(&mut_turn)
#define mut_unlock() pthread_mutex_unlock(&mut_turn)
#endif

static int mut_listed(void)
{
    static int listed = -1;
    if (listed < 0) {
        listed = getenv("MUT_LIST") != NULL;
    }
    return listed;
}

static FILE* mut_open(const char* end, const char* mode)
{
    char path[4096];
    const char* s = getenv("MUT_OUT");
    if (!s || strlen(s) > 4000) {
        return NULL;
    }
    strcpy(path, s);
    strcat(path, end);
#ifdef _WIN32
    {
        wchar_t w[4096], m[8];
        MultiByteToWideChar(CP_UTF8, 0, path, -1, w, 4096);
        MultiByteToWideChar(CP_UTF8, 0, mode, -1, m, 8);
        return _wfopen(w, m);
    }
#else
    return fopen(path, mode);
#endif
}

/* der nächste Mutant hinter n, dessen Funktion bei der letzten Übersetzung gelaufen ist (n = 0: der erste); er läuft
   ab jetzt. 0: keiner mehr, und wieder läuft alles wie heute */
static int64_t mut_after(int64_t n)
{
    int i, next = 0;
    if (!mut_listed()) {
        return 0;
    }
    if (mut_count < 0) {
        FILE* f = fopen(getenv("MUT_LIST"), "r");
        mut_count = 0;
        while (f && mut_count < 1 << 14 && fscanf(f, "%d", &mut_list[mut_count]) == 1) {
            mut_count++;
        }
        if (f) {
            char end[40];
            fclose(f);
#ifdef _WIN32
            snprintf(end, sizeof end, ".run%lu", (unsigned long)GetCurrentProcessId());
#else
            snprintf(end, sizeof end, ".run%lu", (unsigned long)getpid());
#endif
            mut_running = mut_open(end, "wb");
        }
    }
    if (n == 0) {
        memcpy(mut_called, mut_runs, sizeof mut_runs);
    }
    for (i = 0; i < mut_count && next == 0; i++) {
        if (mut_list[i] > n && mut_called[mut_function[mut_list[i]]]) {
            next = mut_list[i];
        }
    }
    if (mut_running) {
        rewind(mut_running);
        fprintf(mut_running, "%8d", next);
        fflush(mut_running);
    }
    mut_start(next);
    if (next == 0) {
        mut_unlock();
    }
    return next;
}

static void mut_found(int64_t n)
{
    int i;
    FILE* f = mut_open("", "ab");
    if (f) {
        fprintf(f, "%d\n", (int)n);
        fclose(f);
    }
    for (i = 0; i < mut_count; i++) {
        if (mut_list[i] == n) {
            mut_list[i] = -1;
        }
    }
}

/* Env::mutNumber(fn), mutSet(n), mutClear(), mutRan(n), mutAfter(n), mutFound(n) */
static int mut_native(rv* out, const char* name, rv* args)
{
    switch (name[0]) {
    case 'A':
        *out = rv_i64(mut_after(args[0].v.i));
        return ST_OK;
    case 'F':
        mut_found(args[0].v.i);
        return ST_OK;
    case 'N': /* an jeder Weiche: vermerkt die Funktion und liefert die Nummer des Mutanten */
        mut_runs[args[0].v.i] = 1;
        if (mut_active < 0) {
            mut_start(mut_from_file());
        }
        *out = rv_i64(mut_active);
        return ST_OK;
    case 'S':
        mut_start(args[0].v.i);
        return ST_OK;
    case 'C':
        if (mut_listed()) {
            mut_lock();
        }
        memset(mut_runs, 0, sizeof mut_runs);
        return ST_OK;
    default: /* Ist die Funktion des Mutanten n seit mutClear gelaufen? */
        *out = rv_bool(mut_runs[mut_function[args[0].v.i]]);
        return ST_OK;
    }
}

