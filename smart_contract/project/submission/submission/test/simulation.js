const VolatileToken = artifacts.require("VolatileToken");
const StableToken = artifacts.require("StableToken");
const MockPriceOracle = artifacts.require("MockPriceOracle");
const MoneyMarket = artifacts.require("MoneyMarket");
const { toWei, fromWei } = web3.utils;
const BN = web3.utils.BN;

const maxUint256 = new BN('2').pow(new BN('256')).sub(new BN('1'));
const getRandomInt = (min, max) => {
    return Math.floor(Math.random() * (max - min + 1)) + min;
};
const getRandomElement = (arr) => {
    return arr[Math.floor(Math.random() * arr.length)];
};

contract("MoneyMarketSimulation", (accounts) => {
    const owner = accounts[0];
    const generalUsers = accounts.slice(1, 11); // 10 users
    const liquidators = accounts.slice(11, 16); // 5 liquidators
    let volatileToken, stableToken, oracle, market;
    const MIN_TRANSACTIONS = 50;
    const MAX_TRANSACTIONS = 200;
    const EVENT_TYPES = ['DEPOSIT', 'BORROW', 'REPAY', 'LIQUIDATE', 'MARKET_CHANGE'];

    before(async () => {
        volatileToken = await VolatileToken.deployed();
        stableToken = await StableToken.deployed();
        oracle = await MockPriceOracle.deployed();
        market = await MoneyMarket.deployed();

        for (const user of generalUsers) {
            await volatileToken.transfer(user, toWei('1000', 'ether'), { from: owner });
            await stableToken.transfer(user, toWei('5000', 'ether'), { from: owner });
            await volatileToken.approve(market.address, maxUint256, { from: user });
            await stableToken.approve(market.address, maxUint256, { from: user });
        }

        for (const liquidator of liquidators) {
            await stableToken.transfer(liquidator, toWei('100000', 'ether'), { from: owner });
            await stableToken.approve(market.address, maxUint256, { from: liquidator });
        }
    });
    const logProtocolState = async (txNum, eventType, liquidationAmountUSD = "0") => {
        const vlPrice = await oracle.getAssetPrice(volatileToken.address);
        const sbPrice = await oracle.getAssetPrice(stableToken.address);
        const totalCollateralVL = await volatileToken.balanceOf(market.address);

        const userData = [];
        for (const userAddress of generalUsers) {
            const collateral = await market.collateralBalance(userAddress, volatileToken.address);
            const debt = await market.userDebt(userAddress, stableToken.address);
            
            let hfString = 'inf';
            if (!debt.isZero()) {
                const healthFactor = await market.getHealthFactor(userAddress);
                hfString = fromWei(healthFactor);
            }

            userData.push({
                id: userAddress,
                collateral: fromWei(collateral),
                debt: fromWei(debt),
                health_factor: hfString 
            });
        }

        const state = {
            tx: txNum,
            event: eventType,
            price_vl: fromWei(vlPrice),
            price_sb: fromWei(sbPrice),
            total_collateral_vl: fromWei(totalCollateralVL),
            users: userData,
            liquidation_amount_usd: liquidationAmountUSD
        };
        console.log(JSON.stringify(state));
    };

    it("should run a randomized simulation and log raw state data", async () => {
        const numTransactions = getRandomInt(MIN_TRANSACTIONS, MAX_TRANSACTIONS);
        // numTransactions = 200; // Fixed number for easier testing
        await logProtocolState(0, "INITIAL_STATE");

        for (let i = 1; i <= numTransactions; i++) {
            const eventType = getRandomElement(EVENT_TYPES);
            let liquidationAmountUSD = "0";

            try {
                switch (eventType) {
                    case 'DEPOSIT': {
                        const user = getRandomElement(generalUsers);
                        const userVlBalance = await volatileToken.balanceOf(user);
                        if (userVlBalance.isZero()) continue;
                        const amount = userVlBalance.mul(new BN(getRandomInt(10, 50))).div(new BN(100));
                        await market.deposit(amount, { from: user });
                        break;
                    }
                    case 'BORROW': {
                        const user = getRandomElement(generalUsers);
                        const borrowingPower = await market.getBorrowingPower(user);
                        if (borrowingPower.isZero()) continue;
                        const debtValue = await market.getDebtValue(user);
                        const availableBorrowingPower = borrowingPower.sub(debtValue);
                        if (availableBorrowingPower.lten(0)) continue;

                        const borrowAmountUSD = availableBorrowingPower.mul(new BN(getRandomInt(20, 100))).div(new BN(100));
                        const sbTokenPrice = await oracle.getAssetPrice(stableToken.address);
                        const borrowAmountSB = borrowAmountUSD.mul(new BN(toWei('1'))).div(sbTokenPrice);

                        await market.borrow(borrowAmountSB, { from: user });
                        break;
                    }
                    case 'REPAY': {
                        let borrower = null;
                        for (const user of generalUsers) {
                            const debt = await market.userDebt(user, stableToken.address);
                            if (!debt.isZero()) {
                                borrower = user;
                                break;
                            }
                        }
                        if (!borrower) continue;
                        const userDebt = (await market.userDebt(borrower, stableToken.address));
                        const repayAmount = userDebt.mul(new BN(getRandomInt(20, 100))).div(new BN(100));
                        if (repayAmount.isZero()) continue;
                        await market.repay(repayAmount, { from: borrower });
                        break;
                    }
                    case 'LIQUIDATE': {
                        const liquidator = getRandomElement(liquidators);
                        for (const user of generalUsers) {
                            const healthFactor = await market.getHealthFactor(user);
                            if (healthFactor.lt(new BN(toWei('1'))) && !healthFactor.isZero()) {
                                const debtBefore = await market.getDebtValue(user);
                                try {
                                    await market.liquidate(user, { from: liquidator });
                                    const debtAfter = await market.getDebtValue(user);
                                    const liquidatedAmount = debtBefore.sub(debtAfter);
                                    liquidationAmountUSD = fromWei(liquidatedAmount);
                                } catch (e) {
                                    // Liquidation failed (e.g., "Debt too small"), just ignore
                                }
                                break; // One liquidation per event
                            }
                        }
                        break;
                    }
                    case 'MARKET_CHANGE': {
                        const currentPrice = await oracle.getAssetPrice(volatileToken.address);
                        let newPrice;
                        if (Math.random() < 0.5) { // Market Crash
                            const reduction = getRandomInt(30, 60);
                            newPrice = currentPrice.mul(new BN(100 - reduction)).div(new BN(100));
                        } else { // Market Gain
                            const increase = getRandomInt(20, 80);
                            newPrice = currentPrice.mul(new BN(100 + increase)).div(new BN(100));
                        }
                        await oracle.setAssetPrice(volatileToken.address, newPrice, { from: owner });
                        break;
                    }
                }
            } catch (error) {
                // Action failed, just continue to the next transaction
            }
            await logProtocolState(i, eventType, liquidationAmountUSD);
        }
    });
});

