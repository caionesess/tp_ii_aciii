import argparse
import os
import m5
from m5.objects import *
from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.classic.private_l1_shared_l2_cache_hierarchy import (
    PrivateL1SharedL2CacheHierarchy,
)
from gem5.components.memory.single_channel import SingleChannelDDR4_2400
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.exit_event import ExitEvent
from gem5.simulate.simulator import Simulator

parser = argparse.ArgumentParser(description="Simulação TLB L1/L2 - Embeddings (4KB vs 2MB)")
parser.add_argument("--bin", required=True)
parser.add_argument("--page-size", choices=["4KB", "2MB"], required=True)
parser.add_argument("--dist", choices=["uniform", "zipf"], required=True)
parser.add_argument("--stlb-entries", type=int, choices=[512, 1024, 2048], required=True)
parser.add_argument("--roi-insts", type=int, default=10_000_000)
args = parser.parse_args()

cache_hierarchy = PrivateL1SharedL2CacheHierarchy(
    l1d_size="32KiB",
    l1i_size="32KiB",
    l2_size="512KiB",
)

memory = SingleChannelDDR4_2400(size="2GiB")

processor = SimpleProcessor(
    cpu_type=CPUTypes.O3,
    isa=ISA.X86,
    num_cores=1,
)

# Configura L1 dTLB (64, 4-way) e L2 STLB (512/1024/2048, 8-way)
is_huge = (args.page_size == "2MB")
o3_core = processor.get_cores()[0].get_simobject()
o3_core.mmu.dtb.size = 64
o3_core.mmu.dtb.assoc = 4
o3_core.mmu.dtb.huge_pages = is_huge

stlb = X86TLB(
    size=args.stlb_entries,
    assoc=8,
    huge_pages=is_huge,
    entry_type="data",
)
o3_core.mmu.dtb.next_level = stlb

board = SimpleBoard(
    clk_freq="3GHz",
    processor=processor,
    memory=memory,
    cache_hierarchy=cache_hierarchy,
)

page_arg = "4kb" if args.page_size == "4KB" else "2mb"
board.set_se_binary_workload(
    binary=BinaryResource(local_path=os.path.abspath(args.bin)),
    arguments=[
        "--vocab", "25000",
        "--dim", "512",
        "--queries", "15000",
        "--dist", args.dist,
        "--page", page_arg,
    ],
)

def on_reset_stats():
    print("[Fase 1 - Setup] Concluído! Iniciando ROI de 10M instruções...")
    m5.stats.reset()
    o3_core.scheduleInstStop(0, args.roi_insts, "m5_exit instruction encountered")
    yield False

simulator = Simulator(
    board=board,
    on_exit_event={
        ExitEvent.WORKBEGIN: on_reset_stats(),
    },
)

print(f"--- Iniciando simulação: Page={args.page_size} | Dist={args.dist} | STLB={args.stlb_entries} ---")
simulator.run()
m5.stats.dump()
print("--- Simulação concluída com sucesso ---")
