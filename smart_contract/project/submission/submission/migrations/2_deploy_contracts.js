const VolatileToken = artifacts.require("VolatileToken");
const StableToken = artifacts.require("StableToken");
const MockPriceOracle = artifacts.require("MockPriceOracle");
const MoneyMarket = artifacts.require("MoneyMarket");
const {toWei} = web3.utils;

module.exports = async function (deployer, network, accounts) {
    const initialSupply = toWei('3000000', 'ether'); // 1,000,000 tokens with 18 decimals

    await deployer.deploy(VolatileToken, initialSupply);
    const volatileTokenInstance = await VolatileToken.deployed();

    await deployer.deploy(StableToken, initialSupply);
    const stableTokenInstance = await StableToken.deployed();

    await deployer.deploy(MockPriceOracle);
    const mockPriceOracleInstance = await MockPriceOracle.deployed();

    await deployer.deploy(MoneyMarket, 
        stableTokenInstance.address, 
        volatileTokenInstance.address, 
        mockPriceOracleInstance.address,

    );
    const moneyMarketInstance = await MoneyMarket.deployed();



    console.log(`StableToken deployed at address: ${stableTokenInstance.address}`);
    console.log(`VolatileToken deployed at address: ${volatileTokenInstance.address}`);
    console.log(`MockPriceOracle deployed at address: ${mockPriceOracleInstance.address}`);
    console.log(`MoneyMarket deployed at address: ${moneyMarketInstance.address}`);


    const owner = accounts[0];
    await stableTokenInstance.transfer(moneyMarketInstance.address, toWei('1000000', 'ether'), {from: owner});
    console.log(`Transferred 1,000,000 StableTokens to MoneyMarket contract`);

    await mockPriceOracleInstance.setAssetPrice(volatileTokenInstance.address, toWei('100', 'ether'), {from: owner});
    await mockPriceOracleInstance.setAssetPrice(stableTokenInstance.address, toWei('1', 'ether'), {from: owner});

    console.log(`Set initial prices in MockPriceOracle: VolatileToken = $100, StableToken = $1`);


    await moneyMarketInstance.setRiskParams(volatileTokenInstance.address, 70, 80, {from: owner});
    console.log(`Set risk parameters for VolatileToken in MoneyMarket contract`);
    await moneyMarketInstance.setRiskParams(stableTokenInstance.address, 90, 95, {from: owner});
    await moneyMarketInstance.setGlobalRiskParams(5, 50, {from: owner});
    console.log(`Set risk parameters for StableToken in MoneyMarket contract`);


}