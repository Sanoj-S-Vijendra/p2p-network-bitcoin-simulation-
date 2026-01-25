import json
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import sys
import numpy as np
import os

def parse_jsonl_file(filepath):
    data_lines = []
    with open(filepath, 'r') as f:
        for line in f:
            try:
                data_lines.append(json.loads(line.strip()))
            except json.JSONDecodeError as e:
                pass
    return pd.DataFrame(data_lines)


def analyze_data(df):
    df['price_vl'] = pd.to_numeric(df['price_vl'])
    df['price_sb'] = pd.to_numeric(df['price_sb'])
    df['total_collateral_vl'] = pd.to_numeric(df['total_collateral_vl'])
    df['liquidation_amount_usd'] = pd.to_numeric(df['liquidation_amount_usd'])
    df['tvl_usd'] = df['total_collateral_vl'] * df['price_vl']
    df['cumulative_liquidations_usd'] = df['liquidation_amount_usd'].cumsum()
    all_metrics = []
    for index, row in df.iterrows():
        price_sb = row['price_sb']
        
        total_borrowings_usd = 0
        total_health_factor = 0
        borrower_count = 0
        under_collateralized_debt_usd = 0
        
        for user in row['users']:
            debt_sb = float(user['debt'])
            health_factor_str = user['health_factor']
            hf = float('inf') if health_factor_str == 'inf' else float(health_factor_str)           
            if debt_sb > 0:
                debt_usd = debt_sb * price_sb
                total_borrowings_usd += debt_usd
                if hf != float('inf'):
                    total_health_factor += hf
                    borrower_count += 1
                if hf < 1.0:
                    under_collateralized_debt_usd += debt_usd
        avg_health_factor = (total_health_factor / borrower_count) if borrower_count > 0 else 0
        
        all_metrics.append({
            'total_borrowings_usd': total_borrowings_usd,
            'avg_health_factor': avg_health_factor,
            'under_collateralized_debt_usd': under_collateralized_debt_usd
        })
    metrics_df = pd.DataFrame(all_metrics, index=df.index)
    df = pd.concat([df, metrics_df], axis=1)
    df['avg_health_factor'] = df['avg_health_factor'].replace(0, np.nan)

    print("Analysis complete.")
    return df

def plot_metrics(df):
    print("Generating plots...")

    plotfile = f'plots_{os.path.basename(sys.argv[1]).replace(".jsonl", "")}'
    
    # Create plots directory if it doesn't exist
    os.makedirs(plotfile, exist_ok=True)
    
    x_axis = df['tx']
    
    # Plot 1: TVL
    fig1, ax1 = plt.subplots(figsize=(12, 6))
    ax1.plot(x_axis, df['tvl_usd'], label='TVL (USD)', color='blue')
    ax1.set_title('Liquidity: Total Value Locked (TVL)', fontsize=14)
    ax1.set_xlabel('Transaction Number')
    ax1.set_ylabel('USD')
    ax1.grid(True, linestyle='--', alpha=0.6)
    ax1.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, p: f'${x:,.0f}'))
    plt.tight_layout()
    plt.savefig(f'{plotfile}/tvl.png', dpi=300, bbox_inches='tight')
    plt.close()

    # Plot 2: Total Borrows
    fig2, ax2 = plt.subplots(figsize=(12, 6))
    ax2.plot(x_axis, df['total_borrowings_usd'], label='Total Borrows (USD)', color='orange')
    ax2.set_title('Demand: Total Outstanding Borrowings', fontsize=14)
    ax2.set_xlabel('Transaction Number')
    ax2.set_ylabel('USD')
    ax2.grid(True, linestyle='--', alpha=0.6)
    ax2.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, p: f'${x:,.0f}'))
    plt.tight_layout()
    plt.savefig(f'{plotfile}/total_borrows.png', dpi=300, bbox_inches='tight')
    plt.close()

    # Plot 3: Average Health Factor
    fig3, ax3 = plt.subplots(figsize=(12, 6))
    ax3.plot(x_axis, df['avg_health_factor'], label='Avg. Health Factor', color='green', marker='.', markersize=4, linestyle='-')
    ax3.axhline(y=1.0, color='red', linestyle='--', label='Liquidation Threshold (1.0)')
    ax3.set_title('Risk: Average Health Factor (of active borrowers)', fontsize=14)
    ax3.set_xlabel('Transaction Number')
    ax3.set_ylabel('Health Factor')
    ax3.set_ylim(bottom=0)
    ax3.grid(True, linestyle='--', alpha=0.6)
    ax3.legend()
    plt.tight_layout()
    plt.savefig(f'{plotfile}/health_factor.png', dpi=300, bbox_inches='tight')
    plt.close()

    # Plot 4: Cumulative Liquidations
    fig4, ax4 = plt.subplots(figsize=(12, 6))
    ax4.plot(x_axis, df['cumulative_liquidations_usd'], label='Cumulative Liquidations (USD)', color='red')
    ax4.set_title('Recovery: Cumulative Liquidations', fontsize=14)
    ax4.set_xlabel('Transaction Number')
    ax4.set_ylabel('USD')
    ax4.grid(True, linestyle='--', alpha=0.6)
    ax4.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, p: f'${x:,.0f}'))
    plt.tight_layout()
    plt.savefig(f'{plotfile}/cumulative_liquidations.png', dpi=300, bbox_inches='tight')
    plt.close()

    # Plot 5: Under-collateralized Debt
    fig5, ax5 = plt.subplots(figsize=(12, 6))
    ax5.plot(x_axis, df['under_collateralized_debt_usd'], label='Under-collateralized Debt (USD)', color='purple')
    ax5.set_title('Solvency: Under-collateralized Debt (Health Factor < 1)', fontsize=14)
    ax5.set_xlabel('Transaction Number')
    ax5.set_ylabel('USD')
    ax5.grid(True, linestyle='--', alpha=0.6)
    ax5.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, p: f'${x:,.0f}'))
    plt.tight_layout()
    plt.savefig(f'{plotfile}/under_collateralized_debt.png', dpi=300, bbox_inches='tight')
    plt.close()

    # Plot 5: Asset Prices
    fig6, ax6 = plt.subplots(figsize=(12, 6))
    ax6.plot(x_axis, df['price_vl'], label='Volatile Asset Price (USD)', color='cyan')
    ax6.plot(x_axis, df['price_sb'], label='Stable Asset Price (USD)', color='magenta')
    ax6.set_title('Asset Prices Over Time', fontsize=14)
    ax6.set_xlabel('Transaction Number')
    ax6.set_ylabel('USD')
    ax6.grid(True, linestyle='--', alpha=0.6)
    ax6.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, p: f'${x:,.2f}'))
    ax6.legend()
    plt.tight_layout()
    plt.savefig(f'{plotfile}/asset_prices.png', dpi=300, bbox_inches='tight')
    plt.close()


def main():
    if len(sys.argv) < 2:
        print("Usage: python analysis.py <input_file.jsonl>")
        sys.exit(1)
    
    input_file = sys.argv[1]
    
    if not os.path.exists(input_file):
        print(f"Error: File '{input_file}' not found.")
        sys.exit(1)
    
    df = parse_jsonl_file(input_file)
    if not df.empty:
        df_analyzed = analyze_data(df)
        plot_metrics(df_analyzed)

if __name__ == "__main__":
    main()
