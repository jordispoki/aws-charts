import os
import boto3
import pytest
from moto import mock_aws
from src.aws_service import list_regions, list_vpcs, get_vpc_resources

@mock_aws
def test_list_regions():
    regions = list_regions()
    assert isinstance(regions, list)
    assert any(r['id'] == 'us-east-1' for r in regions)
    assert any(r['name'] == 'N. Virginia' for r in regions)

@mock_aws
def test_list_vpcs():
    region = 'us-east-1'
    ec2 = boto3.client('ec2', region_name=region)
    # moto might have a default VPC, so we check for at least 1 and match our name
    ec2.create_vpc(CidrBlock='10.0.0.0/16', TagSpecifications=[
        {'ResourceType': 'vpc', 'Tags': [{'Key': 'Name', 'Value': 'Test-VPC'}]}
    ])
    
    vpcs = list_vpcs(region)
    assert len(vpcs) >= 1
    assert any(v['name'] == 'Test-VPC' for v in vpcs)

@mock_aws
def test_get_vpc_resources():
    region = 'us-east-1'
    ec2 = boto3.client('ec2', region_name=region)
    
    # Setup VPC
    vpc = ec2.create_vpc(CidrBlock='10.0.0.0/16', TagSpecifications=[
        {'ResourceType': 'vpc', 'Tags': [{'Key': 'Name', 'Value': 'Test-VPC'}]}
    ])
    vpc_id = vpc['Vpc']['VpcId']
    
    # Setup Subnet
    subnet = ec2.create_subnet(VpcId=vpc_id, CidrBlock='10.0.1.0/24', TagSpecifications=[
        {'ResourceType': 'subnet', 'Tags': [{'Key': 'Name', 'Value': 'Test-Subnet'}]}
    ])
    subnet_id = subnet['Subnet']['SubnetId']
    
    # Setup Instance
    ec2.run_instances(
        ImageId='ami-12345678',
        MinCount=1,
        MaxCount=1,
        SubnetId=subnet_id,
        TagSpecifications=[{'ResourceType': 'instance', 'Tags': [{'Key': 'Name', 'Value': 'Test-Instance'}]}]
    )
    
    # Setup RDS
    rds = boto3.client('rds', region_name=region)
    rds.create_db_subnet_group(
        DBSubnetGroupName='test-group',
        DBSubnetGroupDescription='test group',
        SubnetIds=[subnet_id]
    )
    rds.create_db_instance(
        DBInstanceIdentifier='test-db',
        Engine='postgres',
        DBInstanceClass='db.t3.micro',
        AllocatedStorage=20,
        DBSubnetGroupName='test-group'
    )
    
    resources = get_vpc_resources(region, vpc_id)
    
    assert resources['vpc_id'] == vpc_id
    assert resources['vpc_name'] == 'Test-VPC'
    assert len(resources['subnets']) == 1
    assert resources['subnets'][0]['name'] == 'Test-Subnet'
    assert len(resources['instances']) == 1
    assert resources['instances'][0]['name'] == 'Test-Instance'
