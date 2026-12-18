/* Orbit Windows launcher. Locate the sibling embedded interpreter, including
   when a shortcut has an unrelated working directory. No shell is involved. */
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>

int WINAPI WinMain(HINSTANCE current, HINSTANCE previous, LPSTR args, int show) {
    static wchar_t folder[32768], exe[32768], command[32768];
    DWORD size = GetModuleFileNameW(NULL,folder,32768);
    if (size>0 && size<16000) {
        wchar_t *base = wcsrchr(folder,L'\\');
        if (base) {
            *base=0;
            swprintf(exe,32768,L"%ls\\runtime\\pythonw.exe",folder);
            swprintf(command,32768,L"\"%ls\" -B \"%ls\\app\\start.py\"",exe,folder);
            STARTUPINFOW si={0};
            PROCESS_INFORMATION pi={0};
            si.cb=sizeof(si);
            if(CreateProcessW(exe,command,NULL,NULL,FALSE,0,NULL,folder,&si,&pi)) {
                CloseHandle(pi.hThread);
                CloseHandle(pi.hProcess);
                return 0;
            }
        }
    }
    MessageBoxW(NULL,L"Extract the complete Orbit folder first. Keep Orbit.exe next to the app and runtime folders.",L"Orbit could not start",MB_OK|MB_ICONERROR);
    return 1;
}
