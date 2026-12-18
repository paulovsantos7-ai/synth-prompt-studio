"""Operator output preference; instruction text only, never executes shell commands."""
XCLIP_DIRECTIVE = (
    "Quando fornecer comandos de terminal para Linux/X11 que produzam logs ou diagnósticos, "
    "inclua captura conjunta de stdout/stderr com 2>&1 | tee em um arquivo temporário "
    "de nome apropriado, preserve e informe o status de falha do comando (pipefail em Bash) "
    "e finalize com xclip -selection clipboard -i seguido do caminho exato do log. "
    "Se xclip ou X11 não estiver disponível, mantenha o log e indique a alternativa, sem instalar automaticamente. "
    "Não copie segredos ou dados sensíveis; revise ou filtre o log antes da cópia quando necessário. "
    "Não imponha terminal nem xclip a tarefas que não precisem deles."
)
