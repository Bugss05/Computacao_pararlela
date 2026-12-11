// Hook do Claude Code (PostToolUse): depois de cada alteração a um ficheiro .c, .h ou Makefile,
// compila e corre os testes.
// - Erro ou aviso de compilação: devolve o erro ao Claude (exit 2) para ele corrigir já.
// - Testes a falhar: só informa (o código pode estar a meio), sem bloquear.
// Funciona em Linux e em Windows (Git Bash + MinGW, onde o make se chama mingw32-make).
const fs = require('fs');
const { spawnSync } = require('child_process');

// Devolve o comando make que existir nesta máquina, ou null.
function encontrarMake() {
    for (const nome of ['make', 'mingw32-make']) {
        if (spawnSync(nome, ['--version']).status === 0) return nome;
    }
    return null;
}

let entrada = '';
process.stdin.on('data', (pedaco) => { entrada += pedaco; });
process.stdin.on('end', () => {
    let ficheiro = '';
    try {
        ficheiro = JSON.parse(entrada).tool_input.file_path || '';
    } catch (erro) {
        process.exit(0);
    }
    if (!/(\.c|\.h|Makefile)$/.test(ficheiro) || !fs.existsSync('Makefile')) process.exit(0);

    const make = encontrarMake();
    if (!make) {
        process.stderr.write('Não encontrei make nem mingw32-make: não compilei. Ver docs/instalar-windows.md.');
        process.exit(0);
    }
    const compilacao = spawnSync(make, ['-s'], { encoding: 'utf8' });
    if (compilacao.status !== 0 || /warning/i.test(compilacao.stderr)) {
        process.stderr.write('make falhou ou deu avisos:\n' + (compilacao.stderr || compilacao.stdout).slice(0, 3000));
        process.exit(2);
    }

    const testes = spawnSync('bash', ['tests/correr_testes.sh'], { encoding: 'utf8' });
    const resumo = (testes.stdout || '').split('\n').filter((l) => !l.startsWith('OK')).join('\n').slice(0, 3000);
    console.log(JSON.stringify({
        hookSpecificOutput: {
            hookEventName: 'PostToolUse',
            additionalContext: 'Compilou sem avisos. Testes: ' + resumo
        }
    }));
    process.exit(0);
});
