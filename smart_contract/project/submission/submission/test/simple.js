const VolatileToken = artifacts.require("VolatileToken");
const StableToken = artifacts.require("StableToken");
const MockPriceOracle = artifacts.require("MockPriceOracle");
const MoneyMarket = artifacts.require("MoneyMarket");
const {toWei, fromWei} = web3.utils;

contract("SimpleSimulator", (accounts) => {
    const owner = accounts[0];
    const alice = accounts[1];
    const bob = accounts[2];

    let volatile, stable, oracle, market;

    before (async () => {
        volatile = await VolatileToken.deployed();
        stable =  await StableToken.deployed();
        oracle =  await MockPriceOracle.deployed();
        market =  await MoneyMarket.deployed();
        await stable.transfer(alice, toWei('100', 'ether'), {from: owner});
        await volatile.transfer(alice, toWei('300', 'ether'), {from: owner});
        await stable.transfer(bob, toWei('10000', 'ether'), {from: owner});
        await stable.approve(market.address, toWei('10000', 'ether'), {from: bob});
        await stable.approve(market.address, toWei('10000', 'ether'), {from: alice});

    });
    
    it("Alice deposits 10 VLTokens in the market bank", async () => {
        await volatile.approve(market.address, toWei('10', 'ether'), {from: alice});
        await market.deposit(toWei('10', 'ether'), {from: alice});
        const aliceBalance = await market.collateralBalance(alice, volatile.address);
        console.log(`Alice deposited ${fromWei(aliceBalance, 'ether')} VLTokens as collateral`);

        await market.borrow(toWei('500', 'ether'), {from: alice});
        var debtValue = await market.getDebtValue(alice);
        console.log(`Alice's debt value is ${fromWei(debtValue, 'ether')} USD`);
        var healthFactor = await market.getHealthFactor(alice);
        console.log(`Alice's health factor is ${fromWei(healthFactor, 'ether')}`);

        await oracle.setAssetPrice(volatile.address, toWei('60', 'ether'), {from: owner});
        console.log(`VolatileToken price dropped to $60`);
        healthFactor = await market.getHealthFactor(alice);
        console.log(`Alice's health factor is now ${fromWei(healthFactor, 'ether')}`);

         await market.liquidate(alice, {from: bob});
        debtValue = await market.getDebtValue(alice);
        console.log(`After liquidation, Alice's debt value is ${fromWei(debtValue, 'ether')} USD`);
        healthFactor = await market.getHealthFactor(alice);
        console.log(`After liquidation, Alice's health factor is now ${fromWei(healthFactor, 'ether')}`);

        // await market.repay(toWei('200', 'ether'), {from: alice});
        // debtValue = await market.getDebtValue(alice);
        // console.log(`After repaying $200, Alice's debt value is ${fromWei(debtValue, 'ether')} USD`);



    });

});