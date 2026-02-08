# AWS Charts 📊

![Hero Image](docs/images/hero.png)

A Terminal User Interface (TUI) for visualizing AWS VPC resources using Textual and Graphviz.

## Features
- **Interactive Region/VPC Selection**: Browse and select resources across your AWS account.
- **Auto-Discovery**: Automatically fetches Instances, RDS, ALBs, NAT Gateways, Subnets, and Route Tables.
- **Architectural Diagrams**: Generates logic-aware architectural diagrams with:
    ![Sample Diagram](docs/images/sample_diagram.png)
    - Dedicated Route Table nodes and route summaries.
    - Security Group port correlation (labeled at subnet entry points).
    - Resource IPs (Internal/External) and DNS information.
    - NAT Gateway and Internet Gateway connectivity.
- **Auto-Preview**: Automatically opens the generated diagram in your default viewer (macOS).
- **Persistent State**: Remembers your last selected region and VPC for quick access.

## Prerequisites
- **AWS Credentials**: Configured via environment variables or `~/.aws/credentials`.
- **Graphviz**: Must be installed on your system (`brew install graphviz` on Mac).
- **Python 3.8+**

## Setup
1. Clone the repository.
2. Create and activate a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   *For development/testing, install:*
   ```bash
   pip install -r requirements-dev.txt
   ```

## Usage
Run the application:
```bash
python3 main.py
```

### Keybindings
- `g`: Generate and open the VPC architectural diagram.
- `escape`: Go back to the previous selection screen.
- `q`: Quit the application.

## Development & Testing
To run the automated test suite:
1. Ensure `requirements-dev.txt` is installed.
2. Run `pytest`:
   ```bash
   pytest tests/
   ```

## Project Structure
- `main.py`: The Textual TUI entry point.
- `src/`: Core Python modules:
    - `aws_service.py`: AWS resource discovery layer.
    - `diagram_service.py`: Graphviz DOT generation and rendering logic.
    - `config_service.py`: Handles local state persistence.
- `output/`: Folder where generated diagrams are saved.
- `docs/images/`: Visual assets for documentation.
- `tests/`: Automated unit tests.
