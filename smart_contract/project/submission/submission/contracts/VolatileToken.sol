// SPDX-License-Identifier: MIT
pragma solidity 0.7.6;
import "openzeppelin-solidity/contracts/token/ERC20/ERC20.sol";
contract VolatileToken is ERC20  {
    constructor(uint256 _initialSupply) ERC20("Volatile Token", "VLToken") {
        _mint(msg.sender, _initialSupply);
    }
}
