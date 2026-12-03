# Aplicador de Marca d'Água em Lote

Aplicativo desktop simples em Python (`Pillow` + `CustomTkinter`) para aplicar uma marca d'água em todas as fotos de uma pasta e salvar o resultado em uma nova pasta, sem modificar os arquivos originais.

## Funcionalidades

- Seleção de marca d'água em imagem (`.png`, `.webp`, `.jpg`, `.jpeg`, `.bmp`) com preservação de transparência.
- Seleção de pasta de fotos e geração automática da pasta de destino (`<pasta_origem>_com_marca_dagua`), com opção de alterar.
- Ajustes básicos com padrões prontos para uso:
  - **Posição** (9 pontos fixos ou _Em grade_ repetida pela imagem — padrão: _Inferior Direito_)
  - **Tamanho proporcional** à largura da foto (padrão: `20%`)
  - **Opacidade** (padrão: `80%`)
  - **Margem** uniforme das bordas (padrão: `3%`)
  - **Incluir subpastas** preservando a estrutura de diretórios (opcional)
- Correção automática de orientação EXIF (evita fotos de celular rotacionadas).
- Processamento em paralelo sem travar a interface, com barra de progresso e cancelamento.

## Requisitos

- Python 3.10+ (testado em Python 3.13)

## Instalação

No diretório raiz do projeto (`Adiciona_marca_dagua`):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Como Executar

```powershell
.\.venv\Scripts\python.exe -m src.main
```

## Testes Automatizados

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
