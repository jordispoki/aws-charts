import subprocess
from textual.app import App, ComposeResult
from textual.containers import Container, Vertical, Horizontal
from textual.widgets import Header, Footer, Static, Button, ListItem, ListView, Label, Tree
from textual.screen import Screen, ModalScreen
from textual.binding import Binding
from src import aws_service
from src import diagram_service
from src import config_service

class ErrorScreen(ModalScreen):
    """A modal screen to display errors with a copy button."""
    def __init__(self, error_message: str):
        super().__init__()
        self.error_message = error_message

    def compose(self) -> ComposeResult:
        with Container(id="error-dialog"):
            yield Label("⚠️ Error Occurred", id="error-title")
            yield Label(self.error_message, id="error-message")
            with Horizontal(id="error-buttons"):
                yield Button("Copy", variant="primary", id="copy-btn")
                yield Button("Close", variant="error", id="close-btn")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "copy-btn":
            try:
                process = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
                process.communicate(input=self.error_message.encode('utf-8'))
                self.app.notify("Error text copied to clipboard!", severity="information")
            except Exception as e:
                self.app.notify(f"Failed to copy: {e}", severity="error")
        elif event.button.id == "close-btn":
            self.app.pop_screen()
class RegionSelectScreen(Screen):
    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Label("Select an AWS Region:", id="title")
        yield ListView(id="region_list")
        yield Footer()

    def on_mount(self) -> None:
        try:
            regions = aws_service.list_regions()
            list_view = self.query_one("#region_list", ListView)
            for region in regions:
                label = f"{region['id']} ({region['name']})"
                item = ListItem(Label(label))
                item.region_name = region['id']
                list_view.append(item)
        except Exception as e:
            self.app.push_screen(ErrorScreen(f"Error fetching regions: {e}"))

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if hasattr(event.item, 'region_name'):
            region = event.item.region_name
            config_service.save_config(region=region)
            self.app.push_screen(VpcSelectScreen(region))

class VpcSelectScreen(Screen):
    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.quit", "Quit"),
        Binding("g", "generate_diagram", "Generate Diagram"),
    ]

    def __init__(self, aws_region: str):
        super().__init__()
        self.aws_region = aws_region

    def compose(self) -> ComposeResult:
        yield Header()
        yield Label(f"Select a VPC in {self.aws_region}:", id="title")
        yield ListView(id="vpc_list")
        yield Footer()

    def on_mount(self) -> None:
        try:
            vpcs = aws_service.list_vpcs(self.aws_region)
            list_view = self.query_one("#vpc_list", ListView)
            if not vpcs:
                list_view.append(ListItem(Label("No VPCs found in this region")))
            for vpc in vpcs:
                label = f"{vpc['name']} ({vpc['id']}) - {vpc['cidr']}"
                item = ListItem(Label(label))
                item.vpc_id = vpc['id']
                list_view.append(item)
        except Exception as e:
            self.app.push_screen(ErrorScreen(f"Error fetching VPCs: {e}"))

    def action_generate_diagram(self) -> None:
        list_view = self.query_one("#vpc_list", ListView)
        if list_view.highlighted_child and hasattr(list_view.highlighted_child, 'vpc_id'):
            vpc_id = list_view.highlighted_child.vpc_id
            try:
                self.app.notify(f"Fetching resources for {vpc_id}...", severity="information")
                resources = aws_service.get_vpc_resources(self.aws_region, vpc_id)
                path = f"output/vpc_{vpc_id}_diagram"
                output = diagram_service.generate_vpc_diagram(resources, path)
                self.app.notify(f"Diagram generated: {output}", severity="information")
                # Automatically open on Mac
                subprocess.run(["open", output], check=False)
            except Exception as e:
                self.app.push_screen(ErrorScreen(f"Error generating diagram: {e}"))
        else:
            self.app.notify("Please select a VPC first", severity="warning")

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if hasattr(event.item, 'vpc_id'):
            vpc_id = event.item.vpc_id
            config_service.save_config(vpc_id=vpc_id)
            self.app.push_screen(ResourceViewScreen(self.aws_region, vpc_id))

class ResourceViewScreen(Screen):
    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.quit", "Quit"),
        Binding("g", "generate_diagram", "Generate Diagram"),
    ]

    def __init__(self, aws_region: str, vpc_id: str):
        super().__init__()
        self.aws_region = aws_region
        self.vpc_id = vpc_id
        self.resources = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Label(f"Resources for VPC {self.vpc_id} in {self.aws_region}:", id="title")
        yield Tree(f"VPC: {self.vpc_id}", id="resource_tree")
        yield Footer()

    def on_mount(self) -> None:
        try:
            self.resources = aws_service.get_vpc_resources(self.aws_region, self.vpc_id)
            vpc_name = self.resources.get('vpc_name', 'Unnamed')
            vpc_display = f"{vpc_name} ({self.vpc_id})"
            
            # Update labels
            self.query_one("#title", Label).update(f"Resources for VPC {vpc_display} in {self.aws_region}:")
            
            tree = self.query_one("#resource_tree", Tree)
            tree.root.label = f"VPC: {vpc_display}"
            tree.root.expand()
            
            # Map subnets for easy lookup
            subnet_nodes = {}
            for s in self.resources['subnets']:
                label = f"[b][blue]Subnet:[/blue][/b] {s['name']} ({s['id']})\n   [cyan]{s['cidr']} | {s['az']}[/cyan]"
                node = tree.root.add(label, expand=True)
                subnet_nodes[s['id']] = node

            # Helper to add resource to subnet or root
            def add_to_subnet_or_root(subnet_ids, label, icon="🔹"):
                if not subnet_ids:
                    tree.root.add_leaf(f"{icon} {label}")
                    return
                # Handle cases where multiple subnets are involved (ALB/RDS)
                added = False
                for sid in subnet_ids:
                    if sid in subnet_nodes:
                        subnet_nodes[sid].add_leaf(f"{icon} {label}")
                        added = True
                if not added:
                     tree.root.add_leaf(f"{icon} {label}")

            # Instances (categorized by subnet)
            for i in self.resources['instances']:
                ips = []
                if i.get('private_ip'): ips.append(f"Int: {i['private_ip']}")
                if i.get('public_ip'): ips.append(f"Ext: {i['public_ip']}")
                ip_str = f" [[cyan]{' | '.join(ips)}[/cyan]]" if ips else ""
                
                label = f"[green]Instance:[/green] {i['name']} ({i['id']}) - [white]{i['type']}[/white] [[yellow]{i['state']}[/yellow]]{ip_str}"
                if i.get('subnet_id') in subnet_nodes:
                    subnet_nodes[i['subnet_id']].add_leaf(f"💻 {label}")
                else:
                    tree.root.add_leaf(f"💻 {label}")

            # RDS (categorized by subnets)
            for db in self.resources['rds']:
                end_str = f" [[cyan]{db['endpoint']}[/cyan]]" if db.get('endpoint') else ""
                label = f"[magenta]RDS:[/magenta] {db['id']} ([white]{db['engine']}[/white]) [[yellow]{db['status']}[/yellow]]{end_str}"
                add_to_subnet_or_root(db['subnet_ids'], label, "🗄️")

            # ALBs (categorized by subnets)
            for alb in self.resources['albs']:
                dns_str = f" [[cyan]{alb['dns']}[/cyan]]" if alb.get('dns') else ""
                label = f"[yellow]ALB:[/yellow] {alb['name']} ({alb['id']}){dns_str}"
                add_to_subnet_or_root(alb['subnet_ids'], label, "⚖️")

            # VPC Endpoints
            for vpce in self.resources['vpc_endpoints']:
                label = f"[cyan]VPCE:[/cyan] {vpce['id']} ({vpce['service']}) [[white]{vpce['type']}[/white]]"
                add_to_subnet_or_root(vpce.get('subnet_ids', []), label, "🔗")

            # Global Resources
            global_node = tree.root.add("[b]Global VPC Resources[/b]", expand=True)
            
            # Internet Gateways
            for igw in self.resources['internet_gateways']:
                global_node.add_leaf(f"🌐 [yellow]IGW:[/yellow] {igw['id']}")

            # Client VPN Endpoints
            for cvpn in self.resources['client_vpn_endpoints']:
                cidr_str = f" [[cyan]{cvpn['cidr']}[/cyan]]" if cvpn.get('cidr') else ""
                global_node.add_leaf(f"🛡️ [cyan]VPN:[/cyan] {cvpn['id']} ({cvpn['description']}){cidr_str}")

            # NAT Gateways
            for nat in self.resources['nat_gateways']:
                ip_str = f" [[cyan]Int: {nat['private_ip']} | Ext: {nat['public_ip']}[/cyan]]"
                global_node.add_leaf(f"⚡ [orange]NAT:[/orange] {nat['id']}{ip_str}")

            # Security Groups
            if self.resources['security_groups']:
                sg_node = global_node.add("🔐 [white]Security Groups[/white]", expand=False)
                for sg in self.resources['security_groups']:
                    sg_node.add_leaf(f"{sg['name']} ({sg['id']})")
                
        except Exception as e:
            self.app.push_screen(ErrorScreen(f"Error fetching resources: {e}"))

    def action_generate_diagram(self) -> None:
        if self.resources:
            try:
                path = f"output/vpc_{self.vpc_id}_diagram"
                output = diagram_service.generate_vpc_diagram(self.resources, path)
                self.app.notify(f"Diagram generated: {output}", severity="information")
                # Automatically open on Mac
                subprocess.run(["open", output], check=False)
            except Exception as e:
                self.app.push_screen(ErrorScreen(f"Error generating diagram: {e}"))
        else:
            self.app.notify("Resources not loaded yet", severity="warning")

class AwsChartsApp(App):
    CSS = """
    #title {
        text-align: center;
        background: $accent;
        color: white;
        padding: 1;
        margin: 1;
    }
    ListView {
        margin: 1;
        border: solid $accent;
    }
    Tree {
        margin: 1;
        border: solid $accent;
    }
    #error-dialog {
        width: 60;
        height: auto;
        background: $surface;
        border: thick $error;
        padding: 1;
        content-align: center middle;
    }
    #error-title {
        text-align: center;
        width: 100%;
        color: $error;
        margin-bottom: 1;
        text-style: bold;
    }
    #error-message {
        text-align: center;
        width: 100%;
        margin-bottom: 1;
        border-bottom: solid $error;
    }
    #error-buttons {
        width: auto;
        align: center middle;
    }
    #error-buttons Button {
        margin: 1;
    }
    """
    
    def on_mount(self) -> None:
        self.push_screen(RegionSelectScreen())
        
        config = config_service.load_config()
        last_region = config.get('last_region')
        last_vpc_id = config.get('last_vpc_id')
        
        if last_region:
            self.push_screen(VpcSelectScreen(last_region))
            if last_vpc_id:
                self.push_screen(ResourceViewScreen(last_region, last_vpc_id))

if __name__ == "__main__":
    app = AwsChartsApp()
    app.run()
