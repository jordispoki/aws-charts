from graphviz import Digraph
from typing import Dict, Any
import html

def generate_vpc_diagram(resources: Dict[str, Any], output_path: str = "vpc_diagram"):
    """Generate a Graphviz diagram for the VPC resources."""
    vpc_display_name = f"{resources.get('vpc_name', 'Unnamed')} ({resources['vpc_id']})"
    dot = Digraph(comment=f"VPC: {vpc_display_name}", format='png')
    # Increased spacing for better clarity and 'breathing room'
    dot.attr(rankdir='LR', splines='ortho', nodesep='1.2', ranksep='1.5', pad='0.5')
    dot.attr('node', shape='box', style='rounded,filled', fontname='Arial', fontsize='10')
    # Style for clusters will be applied directly when creating them

    # Map to store resources per subnet
    subnet_resources = {s['id']: [] for s in resources['subnets']}
    global_resources = []

    # Helper to categorize resource
    def categorize(items, key='subnet_id', icon="🔹", color="#ffffff", shape="box"):
        for item in items:
            s_ids = item.get(key)
            if s_ids:
                if isinstance(s_ids, str):
                    if s_ids in subnet_resources:
                        subnet_resources[s_ids].append((item, icon, color, shape))
                    else:
                        global_resources.append((item, icon, color, shape))
                else: # list
                    added = False
                    for sid in s_ids:
                        if sid in subnet_resources:
                            subnet_resources[sid].append((item, icon, color, shape))
                            added = True
                    if not added:
                        global_resources.append((item, icon, color, shape))
            else:
                global_resources.append((item, icon, color, shape))

    # Categorize everything
    categorize(resources['instances'], 'subnet_id', "💻", '#7aa116')
    categorize(resources['rds'], 'subnet_ids', "🗄️", '#b043d1', 'cylinder')
    categorize(resources['albs'], 'subnet_ids', "⚖️", '#fbc02d', 'oval')
    categorize(resources['vpc_endpoints'], 'subnet_ids', "🔗", '#00bcd4', 'diamond')
    categorize(resources.get('nat_gateways', []), 'subnet_id', "⚡", '#ff9900')

    # Main VPC Cluster
    with dot.subgraph(name=f"cluster_{resources['vpc_id']}") as vpc:
        vpc.attr(label=f"VPC: {vpc_display_name}", bgcolor='white', margin='20')

        # Draw Subnets
        for s in resources['subnets']:
            with vpc.subgraph(name=f"cluster_{s['id']}") as sn:
                sn.attr(label=f"Subnet: {s['name']}\n{s['cidr']} ({s['az']})", 
                        bgcolor='#f5faff', color='#2b72b5', margin='15')
                
                # Find the Route Table for this Subnet
                rt_for_subnet = None
                for rt in resources.get('route_tables', []):
                    if s['id'] in rt['associations']:
                        rt_for_subnet = rt
                        break
                
                # If no explicit association, find the 'Main' route table
                if not rt_for_subnet:
                    for rt in resources.get('route_tables', []):
                        if rt['is_main']:
                            rt_for_subnet = rt
                            break
                
                # Add Route Table node with route summary
                if rt_for_subnet:
                    routes_summary = []
                    for r in rt_for_subnet.get('routes', []):
                        dest = r.get('dest', 'Unknown')
                        target = r.get('target', 'Local')
                        # Simplify target names
                        if 'igw-' in target: target = 'IGW'
                        elif 'nat-' in target: target = 'NAT'
                        elif 'pcx-' in target: target = 'Peering'
                        elif 'vpce-' in target: target = 'VPCE'
                        
                        routes_summary.append(f"{html.escape(dest)} → {html.escape(target)}")
                    
                    routes_html = "<BR/>".join(routes_summary[:5]) + ("<BR/>..." if len(routes_summary) > 5 else "")
                    rt_label = f'<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" BGCOLOR="#fff9c4"><TR><TD><B>📝 RT: {rt_for_subnet["id"]}</B></TD></TR><TR><TD ALIGN="LEFT"><FONT POINT-SIZE="7">{routes_html}</FONT></TD></TR></TABLE>>'
                    sn.node(f"rt_{s['id']}", rt_label, shape="none")
                
                # Subnet Anchor
                sn.node(s['id'], label="", shape="none", width="0", height="0")
                
                if rt_for_subnet:
                    sn.edge(f"rt_{s['id']}", s['id'], style="invis")

                # Add resources
                for item, icon, color, shape in subnet_resources[s['id']]:
                    name = item.get('name', item.get('id', 'Resource'))
                    id_str = item['id']
                    
                    extras = []
                    if 'private_ip' in item and item['private_ip']: extras.append(f"Int: {item['private_ip']}")
                    if 'public_ip' in item and item['public_ip']: extras.append(f"Ext: {item['public_ip']}")
                    if 'endpoint' in item and item['endpoint']: extras.append(f"End: {item['endpoint'][:20]}...")
                    if 'dns' in item and item['dns']: extras.append(f"DNS: {item['dns'][:20]}...")
                    
                    ext_str = ("\n" + "\n".join(extras)) if extras else ""
                    label = f"{icon} {name}\n({id_str}){ext_str}"
                    sn.node(item['id'], label, fillcolor=color, color='white', shape=shape)

        # Internet Gateway (Global)
        for igw in resources['internet_gateways']:
            vpc.node(igw['id'], f"🌐 IGW: {igw['id']}", shape='doubleoctagon', fillcolor='#ff9900', color='white')

        # Client VPN (Global)
        for cvpn in resources['client_vpn_endpoints']:
            vpc.node(cvpn['id'], f"🛡️ VPN: {cvpn['id']}\n{cvpn.get('description', '')}", fillcolor='#1e88e5', color='white', shape='hexagon')

        # Global resources
        for item, icon, color, shape in global_resources:
            name = item.get('name', item.get('id', 'Resource'))
            id_str = item['id']
            
            extras = []
            if 'private_ip' in item and item['private_ip']: extras.append(f"Int: {item['private_ip']}")
            if 'public_ip' in item and item['public_ip']: extras.append(f"Ext: {item['public_ip']}")
            if 'endpoint' in item and item['endpoint']: extras.append(f"End: {item['endpoint'][:20]}...")
            if 'dns' in item and item['dns']: extras.append(f"DNS: {item['dns'][:20]}...")
            
            ext_str = ("\n" + "\n".join(extras)) if extras else ""
            label = f"{icon} {name}\n({id_str}){ext_str}"
            vpc.node(item['id'], label, fillcolor=color, color='white', shape=shape)

        # Connections
        for s in resources['subnets']:
            # Find all security groups associated with resources in this subnet
            relevant_sg_ids = set()
            for i in resources['instances']:
                if i.get('subnet_id') == s['id']:
                    relevant_sg_ids.update(i.get('security_groups', []))
            
            for db in resources['rds']:
                if s['id'] in db.get('subnet_ids', []):
                    relevant_sg_ids.update(db.get('security_groups', []))
            
            for alb in resources['albs']:
                if s['id'] in alb.get('subnet_ids', []):
                    relevant_sg_ids.update(alb.get('security_groups', []))
            
            # Aggregate ingress rules from these SGs, including SG names
            sg_summary = []
            for sg in resources['security_groups']:
                if sg['id'] in relevant_sg_ids:
                    if sg.get('ingress'):
                        rules = sorted(list(set(sg['ingress'])))
                        rules_html = "<BR/>".join(html.escape(r) for r in rules)
                        sg_name_html = f"<B>{html.escape(sg['name'])}</B>"
                        sg_summary.append(f"{sg_name_html}<BR/>{rules_html}")
            
            # Find routing target for 0.0.0.0/0
            internet_target = None
            internet_dest = None
            for rt in resources.get('route_tables', []):
                if s['id'] in rt['associations'] or (rt['is_main'] and not any(s['id'] in other_rt['associations'] for other_rt in resources['route_tables'])):
                    for route in rt['routes']:
                        if route['dest'] == '0.0.0.0/0':
                            internet_target = route['target']
                            internet_dest = route['dest']
                            break
            
            # Target node for the edge
            target_node = f"rt_{s['id']}" if any(s['id'] in rt['associations'] or rt['is_main'] for rt in resources.get('route_tables', [])) else s['id']
            
            label_html = None
            if sg_summary or internet_dest:
                inner_elements = []
                if internet_dest:
                    inner_elements.append(f"<B>Dest: {html.escape(internet_dest)}</B>")
                if sg_summary:
                    inner_elements.extend(sg_summary)
                
                inner_html = "<BR/><BR/>".join(inner_elements)
                label_html = f'<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" BGCOLOR="white"><TR><TD><FONT POINT-SIZE="8">{inner_html}</FONT></TD></TR></TABLE>>'

            # Link based on target
            if internet_target:
                linked = False
                # If target is an IGW
                for igw in resources['internet_gateways']:
                    if igw['id'] in internet_target:
                        # Use headlabel to anchor the info box near the subnet arrival
                        vpc.edge(igw['id'], target_node, headlabel=label_html, fontcolor="#d32f2f", color="#9e9e9e", 
                                style="dashed", fontsize="8", labeldistance="4", labelangle="20")
                        linked = True
                        break
                
                # If target is a NAT Gateway
                if not linked:
                    for nat in resources.get('nat_gateways', []):
                        if nat['id'] in internet_target:
                            vpc.edge(nat['id'], target_node, headlabel=label_html, fontcolor="#d32f2f", color="#9e9e9e", 
                                    style="dashed", fontsize="8", labeldistance="4", labelangle="20")
                            linked = True
                            break
                
                # If no direct link found but target exists
                if not linked and internet_target != "Local":
                    vpc.edge(internet_target, target_node, headlabel=label_html, fontcolor="#d32f2f", color="#9e9e9e", 
                            style="dashed", fontsize="8", labeldistance="4", labelangle="20")
            else:
                # Fallback: link to first IGW
                if resources['internet_gateways']:
                    vpc.edge(resources['internet_gateways'][0]['id'], target_node, color="#eeeeee", style="dotted")

    return dot.render(output_path, view=False)
