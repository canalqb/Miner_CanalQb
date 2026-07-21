# Documentação dos Scripts de Build (NerdSoloMiner)

Esta documentação fornece uma descrição técnica e detalhada dos scripts de compilação e empacotamento utilizados no projeto **NerdSoloMiner** pelo sistema de build **PlatformIO**. Ambos os scripts foram modernizados para seguir as melhores práticas do Python 3 (PEP 8, tipagem estática, f-strings, tratamento robusto de erros e testes automatizados).

---

## 1. Visão Geral do Fluxo de Build

No arquivo de configuração `platformio.ini`, os scripts são registrados em duas etapas cruciais através da diretiva `extra_scripts`:

```ini
extra_scripts =
    pre:auto_firmware_version.py
    post:post_build_merge.py
```

1. **Etapa de Pré-Compilação (`pre:auto_firmware_version.py`)**: Executada *antes* de iniciar a compilação do código-fonte C++. Ela injeta dinamicamente no compilador a versão atual do firmware com base no estado do Git.
2. **Etapa de Pós-Compilação (`post:post_build_merge.py`)**: Executada *após* a compilação bem-sucedida, quando o arquivo `firmware.bin` principal é gerado. Ela copia esse binário de atualização (OTA) e cria de forma automatizada uma imagem unificada de fábrica (`factory.bin`), que contém o bootloader, a tabela de partições, e o firmware nos endereços de memória corretos.

---

## 2. Script 1: `auto_firmware_version.py`

### 2.1 Descrição do Arquivo
Este script automatiza a criação da flag de compilação `AUTO_VERSION` contendo a revisão do firmware extraída diretamente do repositório Git. Isso evita a necessidade de atualizar manualmente strings de versão no código a cada commit ou lançamento.

### 2.2 Estrutura de Funções

#### `get_git_version() -> str`
- **Descrição**: Obtém a versão do repositório git atual chamando o comando `git describe --tags --always --dirty`.
- **Como funciona**:
  1. Tenta executar `git describe --tags --always --dirty`.
  2. Se o comando for executado com sucesso (retorno `0`), remove palavras-chave indesejadas como `"Release"` ou `"release"` e remove espaços em branco.
  3. Caso o Git não esteja instalado (`FileNotFoundError`), o repositório não tenha commits ou ocorra qualquer outro erro, ele captura a exceção de forma amigável e retorna `"dev"` como versão de fallback padrão.
- **Retorno**: Uma string representando a versão do firmware (ex: `"v2.0.0-3-g123456"` ou `"dev"`).

#### `get_firmware_specifier_build_flag() -> str`
- **Descrição**: Constrói a flag de definição do pré-processador do compilador GCC (`-D AUTO_VERSION="..."`) usando a string retornada por `get_git_version()`.
- **Retorno**: String formatada (ex: `'-D AUTO_VERSION="v2.0.0"'`).

### 2.3 Detalhamento de Variáveis

| Nome da Variável | Tipo | Escopo | Descrição |
| :--- | :--- | :--- | :--- |
| `env` | `SCons.Script.SConscript.SConsEnvironment` ou `None` | Global | O objeto de ambiente de build injetado pelo PlatformIO/SCons. Se executado fora do PlatformIO (como em testes unitários), é definido como `None` de forma segura. |
| `result` | `subprocess.CompletedProcess` | Local (`get_git_version`) | O objeto retornado pela execução do subprocesso do Git, contendo o código de retorno, stdout e stderr. |
| `version` | `str` | Local (`get_git_version`) | A string de versão limpa obtida a partir do comando Git. |
| `build_version` | `str` | Local (`get_firmware_specifier_build_flag`) | Armazena o resultado da chamada da função `get_git_version()`. |
| `build_flag` | `str` | Local (`get_firmware_specifier_build_flag`) | A string final da flag de compilação enviada ao compilador. |

---

## 3. Script 2: `post_build_merge.py`

### 3.1 Descrição do Arquivo
Este script é executado logo após a geração de `firmware.bin`. Ele detecta a arquitetura do chip ESP32 utilizado na placa de destino (Classic, S2, S3 ou C3), mapeia o layout correto da memória flash e gera o binário final unificado pronto para gravação de fábrica (`factory.bin`). Ele também gerencia o salvamento dos binários organizados em pastas nomeadas de acordo com a versão gerada do firmware.

### 3.2 Estrutura de Funções

#### `get_mcu_from_env(env_obj: Any) -> Optional[str]`
- **Descrição**: Tenta recuperar o microcontrolador (MCU) de destino configurado nas definições de placa do PlatformIO.
- **Como funciona**: Lê `env_obj.BoardConfig().get("build.mcu")` ou consulta a propriedade `env_obj.get("BOARD_MCU")`.
- **Retorno**: Uma string padronizada em maiúsculas representando o chip target (ex: `"ESP32-S3"`, `"ESP32-C3"`, `"ESP32-S2"`, `"ESP32"`) ou `None` caso não seja possível consultar.

#### `detect_esp32_type(bootloader_path: Path, env_obj: Optional[Any] = None) -> str`
- **Descrição**: Identifica o chip de destino.
- **Como funciona**:
  1. Primeiro, consulta o ambiente de build usando `get_mcu_from_env(env_obj)`. Esta é a abordagem principal e altamente confiável.
  2. Como plano de contingência secundário, caso o ambiente não forneça o MCU, abre o arquivo `bootloader.bin` gerado para analisar a assinatura binária do chip no byte `12` (`chip_id`) e o tamanho físico do arquivo.
- **Retorno**: Uma das strings padrão de plataforma: `"ESP32"`, `"ESP32-S3"`, `"ESP32-S2"`, `"ESP32-C3"`.

#### `get_memory_layout(esp_type: str) -> Dict[str, int]`
- **Descrição**: Mapeia os endereços corretos de gravação na memória flash para cada chip de destino.
- **Retorno**: Um dicionário mapeando os arquivos necessários (`bootloader`, `partitions`, `boot_app0` se necessário, e `firmware`) aos seus respectivos offsets de endereço hexadecimais (ex: `0x0000`, `0x8000`, `0x10000`).

#### `get_firmware_version(project_dir: Path) -> str`
- **Descrição**: Obtém a versão do repositório de forma robusta e idêntica à do script pré-build, garantindo consistência completa entre a versão do executável e os nomes dos arquivos gerados.
- **Retorno**: String de versão (ex: `"v2.0.0"` ou `"dev"`).

#### `create_merged_firmware(source: Any, target: Any, env_obj: Any) -> None`
- **Descrição**: Ponto de entrada do script de pós-gravação.
- **Como funciona**:
  1. Carrega os diretórios do projeto e lê os caminhos dos arquivos necessários na pasta temporária de build.
  2. Verifica de forma estrita se o arquivo de firmware de entrada existe.
  3. Detecta a variante do ESP32 e seu layout de memória associado.
  4. Cria um diretório de saída estruturado em `firmware/<versao>/`.
  5. Copia o binário compilado original para servir de arquivo de atualização OTA (nomeado como `<env_name>_firmware.bin`).
  6. Aloca um buffer de memória de 4 MB inicializado com `0xFF` (equivalente ao estado padrão da memória flash apagada).
  7. Mescla os binários (`bootloader.bin`, `partitions.bin`, `boot_app0.bin` se aplicável, e `firmware.bin`) em seus endereços correspondentes no buffer de 4 MB.
  8. Trunca e grava o arquivo final (arredondado para o bloco de 4 KB mais próximo) com o nome `<env_name>_factory.bin`.
  9. **Tratamento de Falhas Críticas**: Se algum arquivo necessário para o merge estiver ausente ou se ocorrer um estouro de tamanho, o script gera uma exceção explícita que interrompe o build do PlatformIO imediatamente, impedindo a distribuição de binários corrompidos.

### 3.3 Detalhamento de Variáveis

| Nome da Variável | Tipo | Escopo | Descrição |
| :--- | :--- | :--- | :--- |
| `project_dir` | `pathlib.Path` | Local (`create_merged_firmware`) | Diretório raiz do projeto PlatformIO. |
| `build_dir` | `pathlib.Path` | Local (`create_merged_firmware`) | Diretório temporário de compilação onde residem os binários brutos compilados. |
| `env_name` | `str` | Local (`create_merged_firmware`) | Nome do ambiente atual que está sendo compilado (ex: `"NerdminerV2"`). |
| `version` | `str` | Local (`create_merged_firmware`) | Versão de firmware limpa usada para nomear a pasta de saída. |
| `bootloader_file` | `pathlib.Path` | Local (`create_merged_firmware`) | Caminho do arquivo de entrada do bootloader. |
| `partitions_file` | `pathlib.Path` | Local (`create_merged_firmware`) | Caminho do arquivo de entrada da tabela de partições. |
| `boot_app0_file` | `pathlib.Path` | Local (`create_merged_firmware`) | Caminho do arquivo de seleção de partição ativa OTA. |
| `firmware_file` | `pathlib.Path` | Local (`create_merged_firmware`) | Caminho do firmware principal gerado pela compilação do código. |
| `esp_type` | `str` | Local (`create_merged_firmware`) | Identificação da variante do chip (ex: `"ESP32-S3"`). |
| `addresses` | `Dict[str, int]` | Local (`create_merged_firmware`) | Mapa de endereços de flash específicos para a arquitetura identificada. |
| `version_dir` | `pathlib.Path` | Local (`create_merged_firmware`) | Pasta de destino final estruturada sob a versão atual do firmware. |
| `factory_file` | `pathlib.Path` | Local (`create_merged_firmware`) | Nome do binário completo unificado que será criado (ex: `NerdminerV2_factory.bin`). |
| `update_file` | `pathlib.Path` | Local (`create_merged_firmware`) | Nome do binário de atualização a ser copiado (ex: `NerdminerV2_firmware.bin`). |
| `merged_size` | `int` | Local (`create_merged_firmware`) | Tamanho máximo da flash simulada no merge (padrão de 4 MB: `0x400000`). |
| `merged_data` | `bytearray` | Local (`create_merged_firmware`) | Buffer binário preenchido com `0xFF` onde os arquivos individuais são mesclados. |
| `max_address` | `int` | Local (`create_merged_firmware`) | Rastreia o endereço máximo gravado para truncar corretamente os `0xFF` no final. |
| `files_to_merge` | `Dict[str, Path]` | Local (`create_merged_firmware`) | Dicionário contendo a lista dinâmica de arquivos físicos que serão inseridos no binário de fábrica. |
| `actual_end` | `int` | Local (`create_merged_firmware`) | Endereço final arredondado para o alinhamento de bloco de 4 KB para otimização da gravação flash. |

---

## 4. Modernizações e Correções Implementadas

1. **Robustez ao Importar e Testar**:
   - Anteriormente, ao tentar importar qualquer um dos arquivos fora do ambiente de compilação ativa do PlatformIO, um erro fatal de `NameError: name 'env' is not defined` ou `NameError: name 'Import' is not defined` ocorria imediatamente, impossibilitando qualquer teste de unidade automatizado.
   - **Solução**: Foram introduzidas proteções `try-except NameError` que detectam se os scripts estão rodando isoladamente ou sob o ambiente de testes unitários.
2. **Substituição de Verificação Bruta de Tamanhos**:
   - A detecção original da variante do ESP32 analisava unicamente o tamanho exato do bootloader compilado. Isso é extremamente frágil porque pequenas mudanças em flags de otimização de compilação ou atualizações no SDK da Espressif poderiam corromper os intervalos esperados.
   - **Solução**: Agora o script lê prioritariamente as definições de hardware do próprio SCons do PlatformIO (`BoardConfig()`), caindo para a análise de arquivo apenas como última opção segura de contingência.
3. **Consistência na Identificação de Versão**:
   - O pré-build e o pós-build utilizavam comandos e opções distintas do Git para descobrir a versão atual, o que gerava inconsistências gritantes de nomes entre a gravação do executável compilado e o arquivo gravado em disco. Ambos foram unificados para usar `git describe --tags --always --dirty`.
4. **Tratamento Seguro de Falhas de Subprocessos**:
   - Tratamento adequado adicionado para ambientes onde o Git não está disponível ou onde o repositório é clonado sem histórico git (ex: zip de download), evitando falhas catastróficas de compilação.
5. **Abortar Compilações Corrompidas**:
   - Em vez de ignorar silenciosamente e escrever arquivos `_factory.bin` incompletos e corrompidos que não bootam no hardware se algum asset estivesse ausente, o script agora interrompe a execução com um erro legível de compilação.
6. **Legibilidade de Código**:
   - Introdução de anotações de tipo de dados em todas as assinaturas de funções, adoção de f-strings para melhoria de desempenho/legibilidade, uso de `pathlib.Path` para operações seguras de sistema de arquivos e substituição de impressões simples por logging estruturado.
7. **Suíte Completa de Testes**:
   - Criado o arquivo `test_scripts.py` contendo uma bateria completa de 12 testes unitários que cobrem todas as condições de erro, layouts de chip, falhas de git e merges com sucesso.
