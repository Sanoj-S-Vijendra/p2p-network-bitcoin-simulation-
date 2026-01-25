// SPDX-License-Identifier: MIT
pragma solidity 0.7.6;
import "openzeppelin-solidity/contracts/token/ERC20/IERC20.sol";
import "openzeppelin-solidity/contracts/access/Ownable.sol";
import "./MockPriceOracle.sol";
contract MoneyMarket is Ownable {
    MockPriceOracle public priceOracle;
    address public stableToken;
    address public volatileToken;
    constructor(address _stableToken, address _volatileToken, address _priceOracle) {
        priceOracle = MockPriceOracle(_priceOracle);
        stableToken = _stableToken;
        volatileToken = _volatileToken;
    }

    //state of the contract
    mapping(address => mapping(address => uint256)) public collateralBalance;
    mapping(address => mapping(address => uint256)) public userDebt;
    mapping(address => uint256) public collateralFactor; 
    mapping(address => uint256) public liquidationThreshold; 
    uint256 public liquidationBonus;
    uint256 public closeFactor;


    uint256 private constant PRECISION = 1e18;
    uint256 private constant PERCENTAGE_PRECISION = 1e2;

    function setRiskParams(
        address asset,
        uint256 _collateralFactor,
        uint256 _liquidationThreshold
    ) external onlyOwner {
        collateralFactor[asset] = _collateralFactor;
        liquidationThreshold[asset] = _liquidationThreshold;
    }

    function setGlobalRiskParams(
        uint256 _liquidationBonus,
        uint256 _closeFactor
    ) external onlyOwner {
        liquidationBonus = _liquidationBonus;
        closeFactor = _closeFactor;
    }

    function deposit(uint256 amount) external {
        require(amount > 0, "Amount must be greater than zero");
        IERC20(volatileToken).transferFrom(msg.sender, address(this), amount);
        collateralBalance[msg.sender][volatileToken] += amount;
    }

    function withdraw(uint256 amount) external {
        require(amount > 0, "Amount must be greater than zero");
        require(collateralBalance[msg.sender][volatileToken] >= amount, "Insufficient collateral");
        collateralBalance[msg.sender][volatileToken] -= amount;
        require(getHealthFactor(msg.sender) >= PRECISION, "Withdrawal would cause undercollateralization");
        IERC20(volatileToken).transfer(msg.sender, amount);
    }

    function borrow(uint256 amount) external {
        require(amount > 0, "Amount must be greater than zero");
        uint256 borrowingPower = getBorrowingPower(msg.sender);
        uint256 debtValue = getDebtValue(msg.sender);
        uint256 amount_usd = (amount * priceOracle.getAssetPrice(stableToken)) / PRECISION;
        require(debtValue + amount_usd <= borrowingPower, "Insufficient borrowing power");
        userDebt[msg.sender][stableToken] += amount;
        IERC20(stableToken).transfer(msg.sender, amount);
    }

    function repay(uint256 amount) external {
        require(amount > 0, "Amount must be greater than zero");
        uint256 user_debt = userDebt[msg.sender][stableToken];
        amount = amount > user_debt ? user_debt : amount;
        IERC20(stableToken).transferFrom(msg.sender, address(this), amount);
        userDebt[msg.sender][stableToken] -= amount;
    }

    function liquidate(address borrower) external {
        uint256 healthFactor = getHealthFactor(borrower);
        require(healthFactor < PRECISION, "Borrower is not undercollateralized");
        uint256 debt = userDebt[borrower][stableToken];
        uint256 close_amount = (debt * closeFactor) / PERCENTAGE_PRECISION;
        uint256 price_stable = priceOracle.getAssetPrice(stableToken);
        uint256 price_volatile = priceOracle.getAssetPrice(volatileToken);
        uint256 volatile_amount = (close_amount * price_stable * (PERCENTAGE_PRECISION + liquidationBonus)) / (price_volatile * PERCENTAGE_PRECISION);

        // Its possible that this volatile amount is greater than the collateral available, so we will seize all the possible colateral and repay a proportional amount of debt

        if (volatile_amount > collateralBalance[borrower][volatileToken]) {
            volatile_amount = collateralBalance[borrower][volatileToken];
            close_amount = (volatile_amount * price_volatile * PERCENTAGE_PRECISION) / (price_stable * (PERCENTAGE_PRECISION + liquidationBonus));
        }
        require(close_amount > 0, "Debt is too small to liquidate");

        IERC20(stableToken).transferFrom(msg.sender, address(this), close_amount);
        userDebt[borrower][stableToken] -= close_amount;
        collateralBalance[borrower][volatileToken] -= volatile_amount;
        IERC20(volatileToken).transfer(msg.sender, volatile_amount);
    }

    function getBorrowingPower(address user) public view returns (uint256) {
        uint256 collateral = collateralBalance[user][volatileToken];
        uint256 price = priceOracle.getAssetPrice(volatileToken);
        uint256 collateral_value = (collateral * price) / PRECISION;
        uint256 factor = collateralFactor[volatileToken];
        return (collateral_value * factor) / PERCENTAGE_PRECISION;
    }

    function getDebtValue(address user) public view returns (uint256) {
        uint256 debt = userDebt[user][stableToken];
        uint256 price = priceOracle.getAssetPrice(stableToken);
        return (debt * price) / PRECISION; 
    }

    function getHealthFactor(address user) public view returns (uint256) {
        uint256 dept_value = getDebtValue(user);
        if (dept_value == 0) {
            return type(uint256).max;
        }
        uint256 collateral = collateralBalance[user][volatileToken];
        uint256 price = priceOracle.getAssetPrice(volatileToken);
        uint256 collateral_value = (collateral * price) / PRECISION;
        uint256 threshold = liquidationThreshold[volatileToken];
        uint256 adjusted_collateral = (collateral_value * threshold) / PERCENTAGE_PRECISION;
        return (adjusted_collateral * PRECISION) / dept_value;
    }
}
