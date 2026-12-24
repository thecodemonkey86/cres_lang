#pragma once
#include <string>
#include <vector>

class Shape {
public:
    explicit Shape(int n);
    ~Shape();
    void add(const std::string& s) { parts.push_back(s); }
    std::string text() const;
    int size() const { return count; }
private:
    int count;
    std::vector<std::string> parts;
};

const std::string& prefix();
