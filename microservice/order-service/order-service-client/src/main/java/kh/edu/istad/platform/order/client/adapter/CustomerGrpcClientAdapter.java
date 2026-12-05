package kh.edu.istad.platform.order.client.adapter;

import net.devh.boot.grpc.client.inject.GrpcClient;
import org.springframework.stereotype.Component;
import vn.istad.common.grpc.customer.CustomerGrpcServiceGrpc;
import vn.istad.common.grpc.customer.CustomerRequest;
import vn.istad.common.grpc.customer.CustomerResponse;

@Component
public class CustomerGrpcClientAdapter {

    @GrpcClient("customer-service")
    private CustomerGrpcServiceGrpc.CustomerGrpcServiceBlockingStub customerStub;

    public CustomerResponse getCustomer(String customerId) {
        CustomerRequest request = CustomerRequest.newBuilder()
                .setId(customerId)
                .build();
        return customerStub.getCustomerById(request);
    }
}