import os
import pytest
from src.diagram_service import generate_vpc_diagram

def test_generate_vpc_diagram_minimal():
    resources = {
        'vpc_id': 'vpc-123',
        'vpc_name': 'Test-VPC',
        'subnets': [
            {'id': 'subnet-1', 'name': 'Public', 'cidr': '10.0.1.0/24', 'az': 'us-east-1a'}
        ],
        'instances': [
            {'id': 'i-1', 'name': 'Web', 'type': 't3.micro', 'state': 'running', 'subnet_id': 'subnet-1', 'private_ip': '10.0.1.5'}
        ],
        'security_groups': [],
        'internet_gateways': [],
        'vpc_endpoints': [],
        'client_vpn_endpoints': [],
        'albs': [],
        'rds': [],
        'route_tables': [],
        'nat_gateways': []
    }
    
    output_path = "tests/test_output"
    try:
        result = generate_vpc_diagram(resources, output_path)
        assert result == f"{output_path}.png"
        assert os.path.exists(result)
        # Cleanup
        if os.path.exists(result):
            os.remove(result)
        if os.path.exists(output_path):
            os.remove(output_path)
    except Exception as e:
        pytest.fail(f"Diagram generation failed: {e}")

def test_generate_vpc_diagram_missing_data():
    resources = {
        'vpc_id': 'vpc-123',
        'subnets': [],
        'instances': [],
        'security_groups': [],
        'internet_gateways': [],
        'vpc_endpoints': [],
        'client_vpn_endpoints': [],
        'albs': [],
        'rds': [],
        'route_tables': [],
        'nat_gateways': []
    }
    # Should not crash even with minimal data
    output_path = "tests/test_output_empty"
    result = generate_vpc_diagram(resources, output_path)
    assert os.path.exists(result)
    os.remove(result)
    os.remove(output_path)
