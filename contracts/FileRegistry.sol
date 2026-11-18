// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract FileRegistry {
    address public owner;

    struct Record {
        bytes32 digest;
        uint256 version;
    }

    mapping(bytes32 => Record) public records;

    event Updated(bytes32 indexed id, bytes32 digest, uint256 version);

    constructor() {
        owner = msg.sender;
    }

    function record(bytes32 id, bytes32 digest) external {
        require(msg.sender == owner, "not owner");
        uint256 version = records[id].version + 1;
        records[id] = Record(digest, version);
        emit Updated(id, digest, version);
    }
}
