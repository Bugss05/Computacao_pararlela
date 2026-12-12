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
    // Em Windows, pôr a pasta do gcc à frente do PATH: senão o compilador pode carregar DLLs
    // com o mesmo nome de outra pasta (ex. Git\mingw64\bin) e morrer sem mensagem de erro.
    const env = Object.assign({}, process.env);
    if (process.platform === 'win32') {
        const onde = spawnSync('where', ['gcc'], { encoding: 'utf8' });
        const gcc = (onde.stdout || '').split(/\r?\n/)[0];
        if (gcc) env.PATH = require('path').dirname(gcc) + ';' + env.PATH;
    }
    const compilacao = spawnSync(make, ['-s'], { encoding: 'utf8', env: env });
    if (compilacao.status !== 0 || /warning/i.test(compilacao.stderr)) {
        // stdout e stderr juntos: o erro do gcc pode vir em qualquer um dos dois.
        const saida = (compilacao.stdout || '') + (compilacao.stderr || '') + (compilacao.error ? String(compilacao.error) : '');
        process.stderr.write('make falhou ou deu avisos (código ' + compilacao.status + '):\n' + saida.slice(0, 3000));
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
