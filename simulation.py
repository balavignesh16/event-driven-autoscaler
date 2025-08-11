import simpy
import csv
# --- Constants for our Physical Machine ---
# We use these to define the server's specs.
HOST_CPU = 20000  # in MIPS (Million Instructions Per Second)
HOST_RAM = 8192   # in MB (8 GB)

# Simple linear power model constants
IDLE_POWER = 150  # Watts
MAX_POWER = 250   # Watts

# --- Correct and Complete PhysicalMachine Class ---
class PhysicalMachine:
    """Represents a physical server in the data center."""
    def __init__(self, env, id):
        self.env = env
        self.id = id
        self.cpu = HOST_CPU
        self.ram = HOST_RAM
        self.vms_running = [] # List to keep track of VMs on this host

    def get_current_utilization(self):
        """Calculates the current total CPU and RAM usage by all VMs."""
        current_cpu_usage = sum(vm.cpu for vm in self.vms_running)
        current_ram_usage = sum(vm.ram for vm in self.vms_running)
        return current_cpu_usage, current_ram_usage

    def get_power_consumption(self):
        """Calculates power consumption based on CPU utilization."""
        used_cpu, _ = self.get_current_utilization()
        cpu_util_percentage = used_cpu / self.cpu if self.cpu > 0 else 0

        if cpu_util_percentage == 0:
            return 0 # Or IDLE_POWER if hosts should consume power when empty

        power = IDLE_POWER + (MAX_POWER - IDLE_POWER) * cpu_util_percentage
        return power

    def has_enough_resources(self, vm_cpu, vm_ram):
        """Checks if the host has enough resources for a new VM."""
        used_cpu, used_ram = self.get_current_utilization()
        return (self.cpu - used_cpu) >= vm_cpu and \
               (self.ram - used_ram) >= vm_ram

    def place_vm(self, vm):
        """'Places' a VM on this host by checking its max requirements."""
        if self.has_enough_resources(vm.max_cpu, vm.max_ram):
            self.vms_running.append(vm)
            print(f"{self.env.now:.2f}: VM {vm.id} ({vm.vm_type}) placed on Host {self.id}.")
            return True
        print(f"{self.env.now:.2f}: Host {self.id} has insufficient resources for VM {vm.id} ({vm.vm_type}).")
        return False
    
class VirtualMachine:
    """A virtual machine with a dynamic resource usage pattern."""
    def __init__(self, env, id, vm_type):
        self.env = env
        self.id = id
        self.vm_type = vm_type
        
        # Static maximums are defined by type
        self.max_cpu, self.max_ram = self._get_max_resources()
        
        # Dynamic current usage starts at 0
        self.cpu = 0
        self.ram = 0

        # The behavior pattern of the VM
        self.usage_pattern = self._get_usage_pattern()
        # Start the VM's behavior process
        self.action = env.process(self.run())

    def _get_max_resources(self):
        """Returns the max CPU and RAM for a VM type."""
        if self.vm_type == 'Registration':
            return 2000, 1024
        elif self.vm_type == 'LiveStream':
            return 4000, 2048
        elif self.vm_type == 'CodingContest':
            return 6000, 4096
        else:
            return 1000, 512

    def _get_usage_pattern(self):
        """Defines a pattern of (duration, cpu_utilization_percent)."""
        if self.vm_type == 'Registration':
            # High initial load, then tapers off
            return [(20, 0.8), (30, 0.4), (1000, 0.2)]
        elif self.vm_type == 'LiveStream':
            # Sustained high load
            return [(1000, 0.7)]
        elif self.vm_type == 'CodingContest':
            # Extremely high load for a fixed duration, then stops
            return [(40, 0.95), (1, 0.0)]
        else:
            return [(1000, 0.5)]

    def run(self):
        """The process that simulates the VM's lifecycle and resource usage."""
        for duration, util_percent in self.usage_pattern:
            self.cpu = self.max_cpu * util_percent
            self.ram = self.max_ram * util_percent # Assume RAM usage scales with CPU
            yield self.env.timeout(duration)
        # VM lifecycle ends
        self.cpu = 0
        self.ram = 0

# --- MAIN SIMULATION LOGIC ---
# --- MAIN SIMULATION LOGIC with DATA LOGGER ---

def data_logger(env, hosts, writer):
    """A process that logs the state of all VMs every second."""
    while True:
        for host in hosts:
            for vm in host.vms_running:
                # Log: timestamp, vm_id, vm_type, cpu_usage, ram_usage
                row = [env.now, vm.id, vm.vm_type, vm.cpu, vm.ram]
                writer.writerow(row)
        yield env.timeout(1) # Log data every 1 simulation second

if __name__ == "__main__":
    print(">>> Starting Data Generation Simulation <<<")
    env = simpy.Environment()

    # Open the CSV file for writing
    with open('simulation_log.csv', 'w', newline='') as f:
        writer = csv.writer(f)
        # Write the header row
        writer.writerow(['timestamp', 'vm_id', 'vm_type', 'cpu_usage', 'ram_usage'])

        # Create Hosts
        hosts = [PhysicalMachine(env, id=1), PhysicalMachine(env, id=2)]
        
        # Define VM Workload
        vm_requests = [
            (0, 'Registration'), (5, 'LiveStream'), (10, 'CodingContest'),
            (15, 'Registration'), (20, 'LiveStream')
        ]
        
        # Start the logger process
        env.process(data_logger(env, hosts, writer))

        # Start the VM placer process (same as before)
        def vm_placer(environment, physical_hosts, requests):
            for i, (arrival_time, vm_type) in enumerate(requests):
                yield environment.timeout(arrival_time - environment.now)
                vm = VirtualMachine(environment, id=i+1, vm_type=vm_type)
                print(f"--- VM Request at {environment.now:.2f}: Requesting a '{vm.vm_type}' VM (ID: {vm.id}) ---")
                
                placed = False
                for host in physical_hosts:
                    if host.has_enough_resources(vm.max_cpu, vm.max_ram):
                        host.place_vm(vm)
                        placed = True
                        break
                if not placed:
                    print(f"!!! PLACEMENT FAILED for VM {vm.id} ({vm.vm_type}) !!!")
        
        env.process(vm_placer(env, hosts, vm_requests))

        # Run the simulation
        env.run(until=60)
    
    print("\n>>> Simulation Finished. Data saved to simulation_log.csv <<<")