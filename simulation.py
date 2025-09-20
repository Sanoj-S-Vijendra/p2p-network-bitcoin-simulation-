'''
Sanoj S Vijendra (22b0916)
'''

from __future__ import annotations
import random
import argparse
from collections import Counter
import numpy as np
import heapq
import queue
import pickle
import json
import sys

block_id_map = {}
block_id=0
transaction_id=0
# total_txns=0
coinbase_txns=0

class BlockTree:
    def __init__(self, root: int):
        self.tree = [{root:-2}]
        self.blocks = set()
        self.id_level_map = {root:0}
        self.orphan_blocks = {} # blocks without parent
    def get_longest_chain_leaves(self) -> list[int]:
        if not self.tree:
            return []
        leaves = []
        for id in self.tree[-1]:
            leaves.append(id)
        return leaves    
    def add_block(self, id: int, prev_blk_id: int):
        if id in self.blocks:
            return
        self.blocks.add(id)
        prev_level = self.id_level_map.get(prev_blk_id, -1)
        if prev_level == -1:
            self.orphan_blocks[id]=prev_blk_id
            return
        curr_level = prev_level + 1
        if curr_level == len(self.tree):
            self.tree.append({id: prev_blk_id})
        else:
            self.tree[curr_level][id] = prev_blk_id
        self.id_level_map[id] = curr_level
        flag = True
        while flag:
            for orphan_id, orphan_prev in self.orphan_blocks.items():
                if orphan_prev == id:
                    self.add_block(orphan_id, orphan_prev)
                    del self.orphan_blocks[orphan_id]
                    flag = False
                    break
            flag = not flag
    def get_active_blocks(self) -> int:
        if not self.tree:
            return 0
        active=0
        seen = set()
        for blk in self.tree[-1]:
            if(blk==-1):
                return 1
            else:
                active+=1
                seen.add(blk)
            parent = self.tree[-1][blk]
            i=len(self.tree)-2
            while(parent!=-2 and i>=0):
                curr = parent
                if(curr not in seen):
                    active+=1
                    seen.add(curr)
                else:
                    break
                parent = self.tree[i][curr]
                i-=1
        return active

class Peer:
    def __init__(self, peer_id: int, speed_type: str, cpu_type: str, balance: float = 0.0):
        self.id = peer_id
        self.speed_type = speed_type
        self.cpu_type = cpu_type
        # self.balance = balance
        self.gen = Block(-2, 0, [])
        self.tree = BlockTree(-1)
        self.prev_blk = -1 # previous block being mined on
        self.mempool=[]
        self.mempool_txn_id_map = {}
    def __repr__(self):
        return f"Peer(ID={self.id}, Speed='{self.speed_type}', CPU='{self.cpu_type}')"
    # def update_balance(self, amount: float):
    #     self.balance += amount

class transactions:
    def __init__(self, id_x: Peer, id_y: Peer, amount: float, timestamp: float):
        global transaction_id
        transaction_id+=1
        self.id = transaction_id
        self.id_x = id_x
        self.id_y = id_y
        self.amount = amount
        self.timestamp = timestamp
    def __repr__(self):
        return f"Transaction(ID={self.id}, From=Peer {self.id_x.id}, To=Peer {self.id_y.id}, Amount={self.amount})"
    
class Block:
    def __init__(self, prev_blk_id: int, timestamp: float, txns: list[transactions]):
        global block_id
        global block_id_map
        block_id+=1
        self.id = block_id
        self.prev_blk_id = prev_blk_id
        self.timestamp = timestamp
        self.txns = txns
        self.size = 1+(len(txns)-1)*8 # in KB
        block_id_map[self.id] = self
        self.balance = {}
    def __repr__(self):
        # return f"Block(ID={self.id}, Prev_Block_ID={self.prev_blk_id}, Transactions={self.txns}, Timestamp={round(self.timestamp/1000,2)}s)"
        return f"Block(ID={self.id}, Prev_Block_ID={self.prev_blk_id}, Timestamp={round(self.timestamp/1000,2)}s)"
    def get_miner_id(self) -> int:
        for txn in self.txns:
            if txn.id_x.id == -1:
                return txn.id_y.id
        return -1

class Blockchain:
    def __init__(self, peers: list[Peer], topology: dict = None):
        self.peers = peers
    def get_peer(self, id:int) -> Peer:
        for peer in self.peers:
            if peer.id == id:
                return peer
        return None
    def create_topology(self):
        n = len(self.peers)
        topology = {peer.id: set() for peer in self.peers}
        flag=True
        print("Creating topology...")
        while(flag):
            # print("Creating new topology...")
            available_ids = list(range(n))
            for i in range(n):
                if(i in topology and len(topology[i])==6):
                    continue
                else:
                    allowed_neighbors = random.randint(3, 6)
                    timeout=0
                    if(len(topology[i])>=allowed_neighbors):
                        continue
                    while(len(topology[i])<allowed_neighbors):
                        if((len(available_ids)==0 and len(topology[i])<3) or (len(available_ids)==1 and available_ids[0]==i and len(topology[i])<3)):
                            flag=False
                            break
                        if(len(available_ids)==0):
                            break
                        neighbor = random.choice(available_ids)
                        if(neighbor!=i and neighbor not in topology[i] and len(topology[neighbor])<6):
                            topology[i].add(neighbor)
                            topology[neighbor].add(i)
                            if(len(topology[neighbor])==6):
                                available_ids.remove(neighbor)
                        timeout+=1
                        if(timeout>10):
                            break
                # print(f"Peer {i} connected to: {sorted(topology[i])}")
                if(flag==False):
                    break
                available_ids.remove(i)
            if(flag==False):
                for key in topology:
                    topology[key]=set()
                    flag=True
            else: flag=False
        print("Topology Created.")
        self.topology = topology
    def total_hash_power(self) -> int:
        hash_power = 0
        for peer in self.peers:
            if peer.cpu_type == "high CPU":
                hash_power+=10
            else:
                hash_power+=1
        return hash_power   

def create_blockchain(n: int, z0: float, z1: float) -> Blockchain:
    if not (0 <= z0 <= 100 and 0 <= z1 <= 100):
        raise ValueError("Percentages z0 and z1 must be between 0 and 100.")
    all_ids = list(range(n))
    random.shuffle(all_ids)
    slow_peers = int(n * (z0 / 100))
    slow_ids = set(all_ids[:slow_peers])
    random.shuffle(all_ids)
    low_cpu_peers = int(n * (z1 / 100))
    low_cpu_ids = set(all_ids[:low_cpu_peers])
    peers = []
    for peer_id in range(n):
        speed = "slow" if peer_id in slow_ids else "fast"
        cpu = "low CPU" if peer_id in low_cpu_ids else "high CPU"
        peers.append(Peer(peer_id, speed, cpu))    
    return Blockchain(peers)

def latency(i: Peer, j: Peer, m: int) -> float:
    c = 0
    if(i.speed_type=="fast" and j.speed_type=="fast"):
        c = 100*1024*1024 # 100 Mbps
    else:
        c = 5*1024*1024 # 5 Mbps
    d_mean = (96*1024*1000)/c # in ms
    d = np.random.exponential(d_mean) # in ms
    p = random.randint(10,500) # in ms
    return p+(m*1000)/c+d # in ms

class Simulator:
    def __init__(self, blockchain: Blockchain, T_tx: float, I: float, max_sim_time: float):
        self.blockchain = blockchain
        self.T = T_tx
        self.I = I
        self.max_sim_time = max_sim_time
        self.current_time = 0.0
        self.event_queue = []
        self.total_power = self.blockchain.total_hash_power()
        self.event_counter = 0

    def schedule_event(self, delay: float, event_type: str, data):
        heapq.heappush(self.event_queue, (self.current_time + delay, self.event_counter, event_type, data))
        self.event_counter+=1

    def run(self):
        print("--- Simulation Starting ---")
        for peer in self.blockchain.peers:
            txn_delay = np.random.exponential(self.T)
            self.schedule_event(txn_delay, 'GENERATE_TRANSACTION', {'peer_id': peer.id})
            self.schedule_event(0, 'START_MINING', {'peer_id': peer.id})

        while self.current_time < self.max_sim_time:
            if not self.event_queue:
                continue
            timestamp, _, event_type, data = heapq.heappop(self.event_queue)
            self.current_time = timestamp
            handler_map = {
                'GENERATE_TRANSACTION': self.handle_generate_transaction,
                'RECEIVE_TRANSACTION': self.handle_receive_transaction,
                'START_MINING': self.handle_start_mining,
                'FINISH_MINING': self.handle_finish_mining,
                'RECEIVE_BLOCK': self.handle_receive_block,
            }
            handler = handler_map.get(event_type)
            if handler:
                handler(data)
        print(f"\n--- Simulation Finished at time: {round(self.current_time / 1000, 2)}s ---")

    def handle_generate_transaction(self, data):
        # global total_txns
        peer = self.blockchain.get_peer(data['peer_id'])
        if not peer: return
        num_peers = len(self.blockchain.peers)
        payee_id = random.randint(0, num_peers - 1)
        while payee_id == peer.id:
            payee_id = random.randint(0, num_peers - 1)
        payee = self.blockchain.get_peer(payee_id)
        amount = round(random.uniform(1.0, 50.0), 2)
        # if peer.balance >= amount:                                      # may be remove this check
        txn = transactions(peer, payee, amount, self.current_time)
        # total_txns+=1
        peer.mempool_txn_id_map[txn.id] = txn
        peer.mempool.append(txn)
        # print(f"Time {round(self.current_time/1000,2)}s: Peer{peer.id} generated {txn}")
        for neigh in self.blockchain.topology[peer.id]:
            msg_len = 8*1000*8 # in bits
            delay = latency(peer, self.blockchain.get_peer(neigh), msg_len)
            self.schedule_event(delay,'RECEIVE_TRANSACTION',{'sender_id': peer.id,'receiver_id': neigh,'txn': txn})
        txn_delay = np.random.exponential(self.T)
        self.schedule_event(txn_delay,'GENERATE_TRANSACTION',{'peer_id': peer.id})

    def handle_receive_transaction(self, data):
        receiver = self.blockchain.get_peer(data['receiver_id'])
        txn = data['txn']
        if((not receiver) or (txn.id in receiver.mempool_txn_id_map)):
            return
        # print(f"Time {round(self.current_time/1000,2)}s: Peer{receiver.id} received {txn} from Peer{data['sender_id']}")
        receiver.mempool_txn_id_map[txn.id] = txn
        receiver.mempool.append(txn)
        for neigh in self.blockchain.topology[receiver.id]:
            if neigh != data['sender_id']:
                msg_len = 8*1000*8 # in bits
                delay = latency(receiver, self.blockchain.get_peer(neigh), msg_len)
                self.schedule_event(delay,'RECEIVE_TRANSACTION', {'sender_id': receiver.id, 'receiver_id': neigh, 'txn': txn})

    def handle_start_mining(self, data):
        peer = self.blockchain.get_peer(data['peer_id'])
        if not peer:
            return
        # prev_block_id = peer.tree.get_longest_chain_leaves()[0]
        min_timestamp = float('inf')
        for blk in peer.tree.get_longest_chain_leaves():
            if blk == -1:
                peer.prev_blk = -1
                break
            blk_timestamp = block_id_map[blk].timestamp
            if blk_timestamp < min_timestamp:
                min_timestamp = blk_timestamp
                peer.prev_blk = blk
        prev_block_id = peer.prev_blk
        prev_block = block_id_map[peer.prev_blk]
        old_balance = prev_block.balance.copy()
        num_txns = random.randint(0,max(min(124, len(peer.mempool))-1,0))
        peer.mempool.sort(key=lambda txn: txn.timestamp)
        txns = []
        i=0
        txns = []
        coinbase = transactions(Peer(-1,"",""),peer,50.0, self.current_time)
        txns.append(coinbase)
        old_balance[peer.id]+=50.0
        while(len(txns)<num_txns):
            if(i==len(peer.mempool)):
                break
            txn = peer.mempool[i]
            # if(txn.id_x.id==-1):
            #     # txns.append(txn)
            #     print("Coin base")
            #     curr_block.balance[txn.id_y.id]+=txn.amount
            if(old_balance[txn.id_x.id]>=txn.amount):
                txns.append(txn)
                old_balance[txn.id_x.id]-=txn.amount
                old_balance[txn.id_y.id]+=txn.amount
            i+=1
        print(f"Time {round(self.current_time/1000,2)}s: Peer{peer.id} started mining on Block{prev_block_id}")
        mining_power = 10.0/self.total_power if peer.cpu_type=="high CPU" else 1.0/self.total_power
        blk_delay = np.random.exponential(self.I/mining_power)
        self.schedule_event(blk_delay,'FINISH_MINING',{'peer_id': peer.id, 'prev_block_id': prev_block_id, 'txns': txns, 'balance': old_balance})

    def handle_finish_mining(self, data):
        peer = self.blockchain.get_peer(data['peer_id'])
        txns = data['txns']
        balance = data['balance']
        if((not peer) or (peer.prev_blk != data['prev_block_id'])):
            print(f"Peer{data['peer_id']} could not finish mining as that block is no longer leaf of longest chain.")
            return
        # id_balance = {peer.id: peer.balance for peer in self.blockchain.peers}
        # while(len(txns)<num_txns):
        #     if(i==len(peer.mempool)):
        #         break
        #     txn = peer.mempool[i]
        #     if(txn.id_x.id==-1):
        #         txns.append(txn)
        #         id_balance[txn.id_y.id]+=txn.amount
        #     elif(id_balance[txn.id_x.id]>=txn.amount):
        #         txns.append(txn)
        #         id_balance[txn.id_x.id]-=txn.amount
        #         id_balance[txn.id_y.id]+=txn.amount
        #     i+=1
        # prev_block = block_id_map[peer.prev_blk]
        curr_block = Block(data['prev_block_id'], self.current_time, txns)
        # curr_block.balance = prev_block.balance.copy()
        # peer.mempool_txn_id_map[coinbase.id] = coinbase
        # curr_block.balance[peer.id]+=50.0
        # curr_block.txns = [coinbase]+txns
        # print(txns)
        # print(curr_block.balance)
        # exit(0)
        # curr_block.txns = txns.copy()
        curr_block.balance = balance.copy()
        peer.tree.add_block(curr_block.id, curr_block.prev_blk_id)
        for txn in curr_block.txns:
            # if(txn.id_x.id!=-1):
            #     txn.id_x.update_balance(-txn.amount)
            #     txn.id_y.update_balance(txn.amount)
            # else:
            #     peer.update_balance(txn.amount)
            peer.mempool_txn_id_map.pop(txn.id, None)
            if txn in peer.mempool:
                peer.mempool.remove(txn)
        print(f"Time {round(self.current_time/1000,2)}s: Peer{peer.id} finished mining and created {curr_block}")
        for neigh in self.blockchain.topology[peer.id]:
            msg_len = curr_block.size*1000*8
            delay = latency(peer, self.blockchain.get_peer(neigh), msg_len)
            self.schedule_event(delay, 'RECEIVE_BLOCK', {'sender_id': peer.id, 'receiver_id': neigh, 'block': curr_block})
        self.schedule_event(0, 'START_MINING',{'peer_id': peer.id})

    def handle_receive_block(self, data):
        # global coinbase_txns
        receiver = self.blockchain.get_peer(data['receiver_id'])
        block = data['block']
        if((not receiver) or (block.id in receiver.tree.blocks)):
            return
        print(f"Time {round(self.current_time/1000,2)}s: Peer{receiver.id} received Block{block.id} from Peer{data['sender_id']}.")
        # txns = block.txns[:]
        # txns.sort(key=lambda txn: txn.timestamp, reverse=True)
        # id_balance = {peer.id: peer.balance for peer in self.blockchain.peers}
        # flag=True
        # for txn in txns:
        #     if txn.id_x.id == -1:
        #         continue
        #     else:
        #         if(id_balance[txn.id_x.id]<0):
        #             flag=False
        #         id_balance[txn.id_x.id] += txn.amount
        #         id_balance[txn.id_y.id] -= txn.amount
        prev_block = block_id_map[block.prev_blk_id]
        prev_balances = prev_block.balance.copy()
        txns = block.txns.copy()
        prev_balances[block.get_miner_id()]+=50.0 #coinbase
        flag=True
        for txn in txns:
            if(txn.id_x.id==-1):
                continue
            else:
                if(prev_balances[txn.id_x.id]<txn.amount):
                    # print(prev_balances, "lldld", txn.id_x.id, txn.amount)
                    # exit(0)
                    flag = False
                else:
                    prev_balances[txn.id_x.id]-=txn.amount
                    prev_balances[txn.id_y.id]+=txn.amount
        if not flag:
            print(f"Time {round(self.current_time/1000,2)}s: Peer{receiver.id} rejected Block{block.id} due to invalid transactions.")
            # for peer_id in id_balance:
            #     self.blockchain.get_peer(peer_id).balance = id_balance[peer_id]
            # blk_miner = block.get_miner_id()
            # if blk_miner != -1:
            #     miner = self.blockchain.get_peer(blk_miner)
            #     for txn in block.txns:
            #         if((txn.id_x.id!=-1) and (txn not in miner.mempool_txn_id_map)):
            #             miner.mempool_txn_id_map[txn.id] = txn
            #             miner.mempool.append(txn)
            return
        print(f"Time {round(self.current_time/1000,2)}s: Peer{receiver.id} received Block{block.id} from Peer{data['sender_id']} and validated it.")
        for txn in block.txns:
            receiver.mempool_txn_id_map.pop(txn.id, None)
            if txn in receiver.mempool:
                receiver.mempool.remove(txn)
        old_longest_chain = len(receiver.tree.tree)
        receiver.tree.add_block(block.id, block.prev_blk_id)
        curr_longest_chain = len(receiver.tree.tree)
        # coinbase_txns+=1
        for neigh in self.blockchain.topology[receiver.id]:
             if neigh != data['sender_id']:
                msg_len = block.size*1000*8
                delay = latency(receiver, self.blockchain.get_peer(neigh), msg_len)
                self.schedule_event(delay, 'RECEIVE_BLOCK', {'sender_id': receiver.id, 'receiver_id': neigh, 'block': block})
        if curr_longest_chain > old_longest_chain:
            self.schedule_event(0, 'START_MINING', {'peer_id': receiver.id})

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Simulate a cryptocurrency network.")
    parser.add_argument("-n", "--num_peers", type=int, default=50, help="Total number of peers in the network.")
    parser.add_argument("-z0", "--percent_slow", type=float, default=50, help="Percentage of 'slow' peers.")
    parser.add_argument("-z1", "--percent_low_cpu", type=float, default=25, help="Percentage of 'low CPU' peers.")
    parser.add_argument("-T", "--mean_txn_time", type=float, default=30, help="Mean time between transactions in sec.")
    parser.add_argument("-I", "--mean_blk_time", type=float, default=6, help="Mean time between blocks in sec.")
    parser.add_argument("-s", "--sim_time", type=float, default=200, help="Simulation time in sec.")
    args = parser.parse_args()
    print(f" Initializing network with the following parameters:")
    print(f"   - Total Peers (n): {args.num_peers}")
    print(f"   - Slow Peers (z0): {args.percent_slow}%")
    print(f"   - Low CPU Peers (z1): {args.percent_low_cpu}%")
    print(f"   - Mean Time Between Transactions (T): {args.mean_txn_time} seconds")
    print(f"   - Mean Time Between Blocks (I): {args.mean_blk_time} seconds")
    print(f"   - Simulation Time: {args.sim_time} seconds")
    print("-" * 40)

    blockchain = create_blockchain(args.num_peers, args.percent_slow, args.percent_low_cpu)
    for peer in blockchain.peers:
        for i in range(len(blockchain.peers)):
            peer.gen.balance[i]=0.0
            block_id_map[-1]=peer.gen
    blockchain.create_topology()
    print("Peers in blockchain are:")
    for peer in blockchain.peers:
        print(peer)
    print("Topology of the blockchain is:")
    for key, value in blockchain.topology.items():
        print(f"Peer {key}:{sorted(value)}")
    simulator = Simulator(blockchain, args.mean_txn_time*1000, args.mean_blk_time*1000, args.sim_time*1000) # converting to ms
    simulator.run()
    print("\n--- Final Blockchain States ---")
    for peer in blockchain.peers:
        print(f"Peer{peer.id}:")
        print("Blockchain:")
        for level, blocks in enumerate(peer.tree.tree):
            print(f" Level {level}: ", end="")
            for blk_id in blocks:
                if(blk_id == -1):
                    print("Genesis ", end="")
                    continue
                print(block_id_map[blk_id], end=" ")
            print()
        print("Blocks: without parents (due to network error): ", peer.tree.orphan_blocks)
    print("\n----Ratio of blocks mined by each peer in longest chain----")
    total_txns = 0
    coin_txns=0
    capped=0
    ratio_cpu = {}
    ratio_speed = {}
    ratio_cpu["low CPU"] = []
    ratio_cpu["high CPU"] = []
    ratio_speed["slow"] = []
    ratio_speed["fast"] = []
    for peer in blockchain.peers:
        own_blks=0
        total_blocks = 0
        for block in peer.tree.blocks:
            if (block == -1):
                continue
            if (block_id_map[block].get_miner_id() == peer.id):
                total_blocks += 1

        if peer.tree.tree:
            longest_chain = []
            for blk in peer.tree.tree[-1]:
                if(blk!=-1):
                    longest_chain.append(blk)
                    break
            print(peer.id)
            print(longest_chain)
            # exit(0)                    
            
            if(peer.id==block_id_map[longest_chain[0]].get_miner_id()):
                own_blks+=1

            

            parent = peer.tree.tree[-1][longest_chain[0]]
            i=len(peer.tree.tree)-2
            while(parent!=-2 and i>=0):
                curr = parent
                capped+=124
                total_txns+=(len(block_id_map[curr].txns))
                if(curr!=-1): coin_txns+=1
                if(curr!=-1):
                    if(peer.id==block_id_map[curr].get_miner_id()):
                        own_blks+=1
                longest_chain.append(curr)
                parent = peer.tree.tree[i][curr]
                i-=1
            longest_chain.reverse()

            ratio_cpu[peer.cpu_type].append(own_blks/total_blocks if total_blocks>0 else 0)
            ratio_speed[peer.speed_type].append(own_blks/total_blocks if total_blocks>0 else 0)

            ratio = round((own_blks/len(longest_chain))*100,2)
            print(f"Peer {peer.id}: {ratio}%", peer.cpu_type, peer.speed_type)
        else:
            print(f"Peer {peer.id}: 0%", peer.cpu_type, peer.speed_type)
        
    ratio_slow = ratio_speed.get("slow", [])
    ratio_slow = np.mean(ratio_slow) if ratio_slow else 0
    ratio_fast = ratio_speed.get("fast", [])
    ratio_fast = np.mean(ratio_fast) if ratio_fast else 0
    ratio_low = ratio_cpu.get("low CPU", [])
    ratio_low = np.mean(ratio_low) if ratio_low else 0
    ratio_high = ratio_cpu.get("high CPU", [])
    ratio_high = np.mean(ratio_high) if ratio_high else 0



    total_txns/=len(blockchain.peers)
    coin_txns/=len(blockchain.peers)
    capped/=len(blockchain.peers)
    print("-----Throughput and Stale Rates -----")
    print(f"Total Transactions Generated: {total_txns}")
    print(f"Total Coinbase Transactions: {coin_txns}")
    print(f"Throughput: {round((total_txns-coin_txns)/(args.sim_time),2)} txns/sec")
    print(f"Capped Throughput (124 txns/block): {round((capped-coin_txns)/(args.sim_time),2)} txns/sec")
    total_blocks = 0
    active_blocks = 0
    for peer in blockchain.peers:
        total_blocks += (len(peer.tree.blocks)+1) # +1 for genesis block
        active_blocks += peer.tree.get_active_blocks()
    stale_blocks = total_blocks-active_blocks
    avg_stale_rate = (stale_blocks / total_blocks) * 100 if total_blocks > 0 else 0
    print(f"Average Stale Rate: {round(avg_stale_rate,2)}%")
    print("\n--- Final Balances ---")
    for peer in blockchain.peers:
        print(f"Peer {peer.id}: {round(block_id_map[peer.prev_blk].balance[peer.id], 2)} coins")

    def block_tree_to_dict(tree):
        blocks = {}
        for blks in tree.tree:
            for blk_id, parent_id in blks.items():
                if blk_id == -1:
                    blk_id = "GENESIS"
                if parent_id == -1:
                    parent_id = "GENESIS"
                if parent_id == -2:
                    parent_id = None
                timestamp = block_id_map[blk_id].timestamp if blk_id in block_id_map else 0
                blocks[blk_id] = {"block_id": blk_id, "parent_id": parent_id, "timestamp": timestamp}
        return {"blocks": blocks}

    for peer in blockchain.peers:
        d =  block_tree_to_dict(peer.tree)
        with open(f'./json/blockchain_tree_peer_{peer.id}.json', 'w') as f:
            json.dump(d, f, indent=4)

    print("Slow Peer Ratio in Longest Chain:", round(ratio_slow*100,2) if ratio_slow else 0, "%")
    print("Fast Peer Ratio in Longest Chain:", round(ratio_fast*100,2) if ratio_fast else 0, "%")
    print("Low CPU Peer Ratio in Longest Chain:", round(ratio_low*100,2) if ratio_low else 0, "%")
    print("High CPU Peer Ratio in Longest Chain:", round(ratio_high*100,2) if ratio_high else 0, "%")

    # print("Blockchain trees saved to individual JSON files.")