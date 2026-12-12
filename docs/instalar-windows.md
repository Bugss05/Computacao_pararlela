# Instalar o necessário em Windows (sem WSL)

Serve para correr o loop de agentes no teu PC com Windows. As medições finais são em Linux.

## O que instalar (3 coisas)

Corre no PowerShell (não precisa de ser administrador, mas o winget pode pedir confirmação):

```powershell
winget install OpenJS.NodeJS.LTS   # Node: os hooks do ECC e o hook do projeto precisam dele
winget install MSYS2.MSYS2         # MSYS2: dá o gcc com OpenMP e o make para Windows
```

Depois abre o terminal **"MSYS2 UCRT64"** (aparece no menu Iniciar) e corre:

```bash
pacman -S --needed mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-make mingw-w64-ucrt-x86_64-libgomp
```

O `libgomp` é a biblioteca do OpenMP: o pacman trata-a como opcional, por isso tem de se pedir
à parte, senão o `-fopenmp` falha. O `make` chama-se `mingw32-make`.

## Pôr o gcc no PATH do Git Bash

Acrescenta isto ao fim de `~/.bashrc` (no Git Bash: `notepad ~/.bashrc`):

```bash
export PATH="/c/msys64/ucrt64/bin:$PATH"
alias make=mingw32-make
```

Fecha e volta a abrir o Git Bash e o Claude Code.

**Importante: compila e mede sempre no Git Bash.** A pasta `C:\Program Files\Git\mingw64\bin`
(que está no PATH do sistema) tem DLLs com o mesmo nome das do MSYS2 (`libzstd`, `libgmp`,
`libwinpthread`) mas de outra versão. Se ela aparecer no PATH antes de `C:\msys64\ucrt64\bin`
(ex. no PowerShell), o gcc morre sem mensagem ("Error 1"). O `~/.bashrc` acima põe o MSYS2 à
frente, e o hook do projeto (`scripts/hook_compilar.js`) faz o mesmo antes de compilar.

## Confirmar

```bash
node --version
gcc --version
echo 'int main(void){return 0;}' | gcc -x c -fopenmp - -o teste && echo "OpenMP ok"
mingw32-make --version
```

Se tudo responder, as mensagens `SessionStart:startup hook failed ... node: command not found`
desaparecem.

## O que não funciona em Windows (e não faz mal)

- **ThreadSanitizer** (`scripts/verificar_corridas.sh`): o gcc do MinGW não o tem. O script avisa
  e o verificador marca o passo como SALTADO. Tem de ser corrido em Linux antes da entrega.
- **valgrind**: não existe em Windows. Mesmo tratamento.
- **Carga da máquina** em `scripts/medir.sh`: em Windows fica 0. As medições do relatório são em Linux.
- **`scripts/hardware.sh`**: sem `lscpu`, mostra só o CPU e o número de threads.
