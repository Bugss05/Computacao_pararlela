// Hook do Claude Code (PostToolUse): depois de cada alteração a um ficheiro .c, .h ou Makefile,
// compila e corre os testes.
// - Erro ou aviso de compilação: devolve o erro ao Claude (exit 2) para ele corrigir já.
// - Testes a falhar: só informa (o código pode estar a meio), sem bloquear.
const fs = require('fs');
const { spawnSync } = require('child_process');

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

    const make = spawnSync('make', ['-s'], { encoding: 'utf8' });
    if (make.status !== 0 || /warning/i.test(make.stderr)) {
        process.stderr.write('make falhou ou deu avisos:\n' + (make.stderr || make.stdout).slice(0, 3000));
        process.exit(2);
    }

    const testes = spawnSync('bash', ['tests/correr_testes.sh'], { encoding: 'utf8' });
    const linhas = testes.stdout.split('\n');
    const resumo = linhas.filter((l) => !l.startsWith('OK')).join('\n').slice(0, 3000);
    console.log(JSON.stringify({
        hookSpecificOutput: {
            hookEventName: 'PostToolUse',
            additionalContext: 'Compilou sem avisos. Testes: ' + resumo
        }
    }));
    process.exit(0);
});
