import subprocess
import os

Import("env")

def get_firmware_specifier_build_flag():
    # Define um valor padrão seguro caso o Git não esteja disponível ou o comando falhe
    default_version = "v0.0.0-UNKNOWN"
    build_version = default_version

    try:
        # Comando: git describe --always --dirty --tags
        # --tags: usa qualquer tag, não apenas as anotadas (mais flexível)
        # --always: sempre retorna um valor, mesmo sem tags
        # --dirty: adiciona '-dirty' se houver modificações locais não commitadas
        ret = subprocess.run(
            ["git", "describe", "--always", "--dirty", "--tags"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True, # Lança exceção se o comando falhar
            # Usar $PROJECT_DIR garante que o comando seja executado na raiz correta do projeto
            cwd=env.subst("$PROJECT_DIR") 
        )
        
        # Remove espaços em branco e quebras de linha
        build_version = ret.stdout.strip()
        
        # Correção específica para tags indesejadas (mantida a sua lógica original)
        build_version = build_version.replace('Release', '')
        
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        # Trata erros como 'git' não encontrado ou comando falhou
        print(f"AVISO: Falha ao obter a versão do Git. Usando a versão padrão: {default_version}")
        print(f"Detalhes do erro: {e}")
        build_version = default_version

    # Define a flag de compilação com a versão
    # O uso de f-string e as barras invertidas triplas (\\\"...\") é crucial
    # para escapar as aspas corretamente para o pré-processador C/C++
    build_flag = f'-D AUTO_VERSION=\\\"{build_version}\\\"'
    
    print(f"Revisão do Firmware: {build_version}")
    return build_flag

# Adiciona a flag de compilação ao ambiente do PlatformIO
env.Append(
    BUILD_FLAGS=[get_firmware_specifier_build_flag()]
)
