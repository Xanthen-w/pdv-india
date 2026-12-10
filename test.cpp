#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;
using ll = long long;
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    ll t = 1;
    cin >> t;
    while(t--) {
        ll n;
        cin >> n;
        ll count = 1;
        string s;
        cin >> s;
        for(ll i=1; i<n; i++) {
            if(s[i] == s[i-1]) {
                count++;
            }else break;
        }
        cout << count << endl;

    }
    return 0;
}