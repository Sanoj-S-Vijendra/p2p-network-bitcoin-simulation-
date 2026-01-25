// SPDX-License-Identifier: MIT
pragma solidity 0.7.6;
import "openzeppelin-solidity/contracts/access/Ownable.sol";
contract MockPriceOracle is Ownable {
    mapping(address => uint256) public assetPrices;
    function getAssetPrice(address _token) external view returns (uint256) {
        uint256 price = assetPrices[_token];
        return price;
    }
    function setAssetPrice(address _token, uint256 _price) external onlyOwner {
        assetPrices[_token] = _price;
    }
}
