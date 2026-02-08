import boto3
from typing import List, Dict, Any

REGION_NAMES = {
    "us-east-1": "N. Virginia",
    "us-east-2": "Ohio",
    "us-west-1": "N. California",
    "us-west-2": "Oregon",
    "af-south-1": "Cape Town",
    "ap-east-1": "Hong Kong",
    "ap-south-1": "Mumbai",
    "ap-northeast-3": "Osaka",
    "ap-northeast-2": "Seoul",
    "ap-southeast-1": "Singapore",
    "ap-southeast-2": "Sydney",
    "ap-northeast-1": "Tokyo",
    "ca-central-1": "Central",
    "eu-central-1": "Frankfurt",
    "eu-west-1": "Ireland",
    "eu-west-2": "London",
    "eu-south-1": "Milan",
    "eu-west-3": "Paris",
    "eu-north-1": "Stockholm",
    "me-south-1": "Bahrain",
    "sa-east-1": "São Paulo",
    "us-gov-east-1": "GovCloud (US-East)",
    "us-gov-west-1": "GovCloud (US-West)"
}

def list_regions() -> List[Dict[str, str]]:
    """List all available regions for EC2 with friendly names."""
    ec2 = boto3.client('ec2', region_name='us-east-1')
    regions = ec2.describe_regions()
    
    region_list = []
    for r in regions['Regions']:
        rid = r['RegionName']
        name = REGION_NAMES.get(rid, "Other")
        region_list.append({'id': rid, 'name': name})
        
    return sorted(region_list, key=lambda x: x['id'])

def list_vpcs(region_name: str) -> List[Dict[str, str]]:
    """List all VPCs in a given region."""
    ec2 = boto3.client('ec2', region_name=region_name)
    vpcs = ec2.describe_vpcs()
    
    vpc_list = []
    for vpc in vpcs['Vpcs']:
        name = "Unnamed"
        if 'Tags' in vpc:
            for tag in vpc['Tags']:
                if tag['Key'] == 'Name':
                    name = tag['Value']
                    break
        vpc_list.append({
            'id': vpc['VpcId'],
            'name': name,
            'cidr': vpc['CidrBlock']
        })
    return vpc_list

def get_vpc_resources(region_name: str, vpc_id: str) -> Dict[str, Any]:
    """Fetch resources within a specific VPC, including ALB and RDS."""
    ec2 = boto3.client('ec2', region_name=region_name)
    elbv2 = boto3.client('elbv2', region_name=region_name)
    rds = boto3.client('rds', region_name=region_name)
    
    # Fetch VPC Details (for Name)
    vpc_data = ec2.describe_vpcs(VpcIds=[vpc_id])
    vpc_name = "Unnamed"
    if vpc_data['Vpcs'] and 'Tags' in vpc_data['Vpcs'][0]:
        for tag in vpc_data['Vpcs'][0]['Tags']:
            if tag['Key'] == 'Name':
                vpc_name = tag['Value']
                break

    # Fetch Subnets
    subnets = ec2.describe_subnets(Filters=[{'Name': 'vpc-id', 'Values': [vpc_id]}])
    
    # Fetch Instances
    instances = ec2.describe_instances(Filters=[{'Name': 'vpc-id', 'Values': [vpc_id]}])
    
    # Fetch Security Groups
    sgs = ec2.describe_security_groups(Filters=[{'Name': 'vpc-id', 'Values': [vpc_id]}])
    
    # Fetch Internet Gateways
    igws = ec2.describe_internet_gateways(Filters=[{'Name': 'attachment.vpc-id', 'Values': [vpc_id]}])
    
    # Fetch VPC Endpoints
    vpc_endpoints = ec2.describe_vpc_endpoints(Filters=[{'Name': 'vpc-id', 'Values': [vpc_id]}])
    
    # Fetch Load Balancers
    albs = elbv2.describe_load_balancers()
    relevant_albs = [alb for alb in albs['LoadBalancers'] if alb.get('VpcId') == vpc_id]
    
    # Fetch RDS Instances
    db_instances = rds.describe_db_instances()
    relevant_rds = [db for db in db_instances['DBInstances'] if db['DBSubnetGroup']['VpcId'] == vpc_id]

    # Fetch NAT Gateways
    nat_gateways = ec2.describe_nat_gateways(Filters=[{'Name': 'vpc-id', 'Values': [vpc_id]}])
    relevant_nats = [nat for nat in nat_gateways['NatGateways'] if nat['State'] != 'deleted']

    # Fetch Client VPN Endpoints
    relevant_client_vpn = []
    try:
        client_vpn_endpoints = ec2.describe_client_vpn_endpoints()
        for cvpn in client_vpn_endpoints['ClientVpnEndpoints']:
            try:
                associations = ec2.describe_client_vpn_target_networks(ClientVpnEndpointId=cvpn['ClientVpnEndpointId'])
                if any(assoc['VpcId'] == vpc_id for assoc in associations['ClientVpnTargetNetworks']):
                    relevant_client_vpn.append(cvpn)
            except:
                continue
    except:
        pass

    # Fetch Route Tables
    route_tables = ec2.describe_route_tables(Filters=[{'Name': 'vpc-id', 'Values': [vpc_id]}])
    
    # Structure the data
    resources = {
        'vpc_id': vpc_id,
        'vpc_name': vpc_name,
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
    
    for rt in route_tables['RouteTables']:
        rt_info = {
            'id': rt['RouteTableId'],
            'associations': [assoc.get('SubnetId') for assoc in rt.get('Associations', []) if assoc.get('SubnetId')],
            'is_main': any(assoc.get('Main') for assoc in rt.get('Associations', [])),
            'routes': []
        }
        for route in rt.get('Routes', []):
            dest = route.get('DestinationCidrBlock') or route.get('DestinationIpv6CidrBlock') or "Unknown"
            target = route.get('InternetGatewayId') or route.get('NatGatewayId') or route.get('VpcPeeringConnectionId') or route.get('GatewayId') or "Local"
            rt_info['routes'].append({'dest': dest, 'target': target})
        resources['route_tables'].append(rt_info)
    
    for subnet in subnets['Subnets']:
        name = "Unnamed"
        if 'Tags' in subnet:
            for tag in subnet['Tags']:
                if tag['Key'] == 'Name':
                    name = tag['Value']
                    break
        resources['subnets'].append({
            'id': subnet['SubnetId'],
            'name': name,
            'cidr': subnet['CidrBlock'],
            'az': subnet['AvailabilityZone']
        })
        
    for reservation in instances['Reservations']:
        for instance in reservation['Instances']:
            name = "Unnamed"
            if 'Tags' in instance:
                for tag in instance['Tags']:
                    if tag['Key'] == 'Name':
                        name = tag['Value']
                        break
            resources['instances'].append({
                'id': instance['InstanceId'],
                'name': name,
                'type': instance['InstanceType'],
                'state': instance['State']['Name'],
                'subnet_id': instance.get('SubnetId'),
                'private_ip': instance.get('PrivateIpAddress'),
                'public_ip': instance.get('PublicIpAddress'),
                'security_groups': [sg['GroupId'] for sg in instance.get('SecurityGroups', [])]
            })
            
    for sg in sgs['SecurityGroups']:
        ingress_rules = []
        for perm in sg.get('IpPermissions', []):
            # Focus on rules allowing traffic from everywhere (0.0.0.0/0)
            from_anywhere = any(ip_range['CidrIp'] == '0.0.0.0/0' for ip_range in perm.get('IpRanges', []))
            if from_anywhere:
                port_info = f"{perm.get('FromPort')}->{perm.get('ToPort')}" if 'FromPort' in perm else "All"
                protocol = perm.get('IpProtocol', 'All')
                ingress_rules.append(f"{protocol}:{port_info}")
        
        resources['security_groups'].append({
            'id': sg['GroupId'],
            'name': sg['GroupName'],
            'ingress': ingress_rules
        })
        
    for igw in igws['InternetGateways']:
        resources['internet_gateways'].append({
            'id': igw['InternetGatewayId']
        })

    for vpce in vpc_endpoints['VpcEndpoints']:
        resources['vpc_endpoints'].append({
            'id': vpce['VpcEndpointId'],
            'service': vpce['ServiceName'],
            'type': vpce['VpcEndpointType'],
            'subnet_ids': vpce.get('SubnetIds', [])
        })

    for cvpn in relevant_client_vpn:
        resources['client_vpn_endpoints'].append({
            'id': cvpn['ClientVpnEndpointId'],
            'description': cvpn.get('Description', 'No description'),
            'cidr': cvpn.get('ClientCidrBlock')
        })

    for alb in relevant_albs:
        resources['albs'].append({
            'id': alb['LoadBalancerArn'].split('/')[-1],
            'name': alb['LoadBalancerName'],
            'dns': alb['DNSName'],
            'subnet_ids': [az['SubnetId'] for az in alb['AvailabilityZones']],
            'security_groups': alb.get('SecurityGroups', [])
        })

    for db in relevant_rds:
        resources['rds'].append({
            'id': db['DBInstanceIdentifier'],
            'engine': db['Engine'],
            'status': db['DBInstanceStatus'],
            'endpoint': db.get('Endpoint', {}).get('Address'),
            'subnet_ids': [s['SubnetIdentifier'] for s in db['DBSubnetGroup']['Subnets']],
            'security_groups': [sg['VpcSecurityGroupId'] for sg in db.get('VpcSecurityGroups', [])]
        })
        
    for nat in relevant_nats:
        resources['nat_gateways'].append({
            'id': nat['NatGatewayId'],
            'subnet_id': nat['SubnetId'],
            'state': nat['State'],
            'private_ip': nat.get('NatGatewayAddresses', [{}])[0].get('PrivateIp'),
            'public_ip': nat.get('NatGatewayAddresses', [{}])[0].get('PublicIp')
        })
        
    return resources
